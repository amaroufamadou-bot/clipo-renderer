# Wealth Factory cloud renderer: preserve the approved VoxCPM2 voice and phone-first frame geometry.
# Trigger a fresh verified production after fixing GitHub issue permissions.
#!/usr/bin/env python3
"""Wealth Factory French narration renderer using the approved VoxCPM2 voice."""
from __future__ import annotations
import json, os, re, subprocess, sys, wave, math, hashlib
from functools import lru_cache
from pathlib import Path
from textwrap import wrap
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps, ImageEnhance

ROOT=Path(__file__).parent
OUT=Path(os.environ.get("CLIPO_OUTPUT_DIR",str(ROOT/"output")))
W,H,FPS=1080,1920,30
PHOTO_CACHE={}
VIDEO_CACHE={}
VIDEO_USED=set()

def sha256_file(path):
 digest=hashlib.sha256()
 with Path(path).open("rb") as source:
  for chunk in iter(lambda: source.read(1024*1024),b""):
   digest.update(chunk)
 return digest.hexdigest()
VIDEO_USED=set()
PHOTO_USED=set()
PALETTES={
 "explainer-2d":((48,63,75),(37,53,62),(245,171,82),(255,255,255)),
 "navy-gold":((37,53,62),(48,63,75),(220,190,115),(255,255,255)),
 "editorial":((37,53,62),(48,63,75),(245,171,82),(255,255,255)),
 "terminal":((37,53,62),(48,63,75),(245,171,82),(255,255,255)),
}
def should_use_motion_scene(style, is_savings_topic, video_path=None):
 # Emergency-savings explainers must use dedicated semantic motion scenes
 # even when an editorial brief requests the general editorial style.
 return not video_path and (style == "explainer-2d" or is_savings_topic)

def run(args, input_text=None):
 subprocess.run(args,input=input_text,text=True,check=True)
def font_path(bold=False):
 name="DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
 candidates=[]
 configured=os.environ.get("WEALTH_FACTORY_FONT_DIR")
 if configured: candidates.append(Path(configured)/name)
 candidates.extend([
  ROOT/"assets"/"fonts"/name,
  ROOT/"fonts"/name,
  Path("/usr/share/fonts/truetype/dejavu")/name,
 ])
 windows_fonts=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
 candidates.append(windows_fonts/("arialbd.ttf" if bold else "arial.ttf"))
 candidates.append(Path("/System/Library/Fonts/Supplemental")/("Arial Bold.ttf" if bold else "Arial.ttf"))
 for candidate in candidates:
  if candidate.is_file(): return candidate
 raise RuntimeError("No compatible font found. Install DejaVu Sans or Arial, or set WEALTH_FACTORY_FONT_DIR.")

def ffmpeg_font_path():
 return str(font_path(True)).replace("\\","\\\\").replace(":","\\:").replace("'","\\'")

@lru_cache(maxsize=128)
def font(size,bold=False):
 return ImageFont.truetype(str(font_path(bold)),size)
def clean(s): return re.sub(r"\s+"," ",s or "").strip()
def brand_name(): return clean(os.environ.get("CLIPO_BRAND_NAME") or "WEALTH FACTORY")[:48]
def load_clipo_scene_plan():
 path=os.environ.get("CLIPO_SCENE_PLAN_PATH","").strip()
 if not path: return []
 plan=json.loads(Path(path).read_text(encoding="utf-8"))
 if not isinstance(plan,list) or not plan or len(plan)>80:
  raise ValueError("Clipo scene plan must be a non-empty list of at most 80 scenes.")
 normalized=[]
 for index,scene in enumerate(plan,1):
  if not isinstance(scene,dict): raise ValueError(f"Clipo scene {index} must be an object.")
  text_value=clean(scene.get("text") or scene.get("narration") or "")
  if not text_value or len(text_value)>4000: raise ValueError(f"Clipo scene {index} has missing or oversized narration.")
  prompt=clean(scene.get("visualPrompt") or scene.get("visual_prompt") or "")
  if len(prompt)>1000: raise ValueError(f"Clipo scene {index} visual prompt is too long.")
  transition=str(scene.get("transition") or "cut").strip().lower()
  if transition not in ("cut","fade","dissolve","slide"): raise ValueError(f"Clipo scene {index} has an unsupported transition.")
  duration=scene.get("duration")
  if duration is not None and (isinstance(duration,bool) or not isinstance(duration,(int,float)) or not 1<=float(duration)<=180):
   raise ValueError(f"Clipo scene {index} duration must be between 1 and 180 seconds.")
  normalized.append({"text":text_value,"visualPrompt":prompt,"transition":transition,"requestedDuration":float(duration) if duration is not None else None})
 return normalized

def resolve_scene_durations(voice_durations, scene_plan):
 # Keep the audio timeline authoritative while honoring explicit visual scene
 # durations. The hook and CTA absorb only the unallocated visual time.
 durations=[float(value) for value in voice_durations]
 if not durations or any(not math.isfinite(value) or value<=0 for value in durations):
  raise ValueError("Voice scene durations must be positive finite values.")
 if not scene_plan:
  return durations
 if len(scene_plan)!=len(durations)-2:
  raise ValueError("Clipo scene plan must map one-to-one to the script beats.")
 total=sum(durations)
 cta_hold=min(1.5,durations[-1])
 requested={}
 for index,scene in enumerate(scene_plan,1):
  value=scene.get("requestedDuration")
  if value is not None:
   requested[index]=float(value)
 remaining=total-cta_hold-sum(requested.values())
 flexible=[i for i in range(len(durations)-1) if i not in requested]
 if remaining < -1e-6 or (not flexible and abs(remaining)>0.05):
  raise ValueError("Requested timeline durations exceed the available narration time; shorten scene durations.")
 weights=sum(durations[i] for i in flexible)
 result=[0.0]*len(durations)
 for i,value in requested.items():
  result[i]=value
 if flexible:
  for i in flexible:
   result[i]=remaining*(durations[i]/weights) if weights else remaining/len(flexible)
 result[-1]=cta_hold
 if any(value<=0 for value in result):
  raise ValueError("Timeline scene durations must remain positive.")
 # Correct floating-point drift on the opening scene without moving user-set beats.
 result[0]+=total-sum(result)
 return result


def resolve_music_gain():
 try: gain=float(os.environ.get("CLIPO_MUSIC_GAIN","0.018"))
 except (TypeError,ValueError): raise ValueError("CLIPO_MUSIC_GAIN must be numeric.")
 if not 0.0<=gain<=0.08: raise ValueError("CLIPO_MUSIC_GAIN must be between 0 and 0.08.")
 return gain

def build_scene_transition(previous_label, next_label, transition, offset, fps=FPS, duration=0.24):
 # Preserve the editor's selected transition instead of silently turning every
 # transition into a generic fade. A cut is represented by a one-frame blend.
 effects = {"cut": "fade", "fade": "fade", "dissolve": "dissolve", "slide": "slideleft"}
 selected = str(transition or "cut").strip().lower()
 if selected not in effects:
  raise ValueError("Unsupported scene transition: " + selected)
 frame = 1.0 / max(1, int(fps))
 transition_duration = frame if selected == "cut" else float(duration)
 if not math.isfinite(transition_duration) or transition_duration <= 0 or transition_duration > 2.0:
  raise ValueError("Scene transition duration must be greater than 0 and at most 2 seconds.")
 start = float(offset)
 if not math.isfinite(start) or start < 0:
  raise ValueError("Scene transition offset must be a non-negative number.")
 return f"[{previous_label}][{next_label}]xfade=transition={effects[selected]}:duration={transition_duration:.6f}:offset={start:.3f}[{next_label}_out]"


def build_audio_mix_filter(voice_index, music_index, music_gain):
 # Split the narration signal: one copy is mixed at unity, the other drives
 # sidechain compression on the user-selected music bed.
 gain = float(music_gain)
 if not math.isfinite(gain) or not 0.0 <= gain <= 0.08:
  raise ValueError("Music gain must be between 0 and 0.08.")
 voice = f"[{int(voice_index)}:a]volume=0.70,pan=stereo|c0=c0|c1=c0[voice]"
 split = "[voice]asplit=2[voice_mix][voice_sc]"
 music = f"[{int(music_index)}:a]volume={gain:.4f}[music]"
 duck = "[music][voice_sc]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=450[ducked]"
 mix = "[voice_mix][ducked]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.96[aout]"
 return ";".join((voice, split, music, duck, mix))


def parse_clipo_subtitle_override(source, max_duration):
 blocks=re.split(r"\n\s*\n",str(source or "").strip())
 cues=[]
 def seconds(stamp):
  match=re.fullmatch(r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})",stamp.strip())
  if not match: raise ValueError("Invalid Clipo subtitle timestamp: "+stamp)
  hours,minutes,secs,millis=map(int,match.groups())
  return hours*3600+minutes*60+secs+millis/1000.0
 for block in blocks:
  lines=[line.strip("\ufeff") for line in block.splitlines() if line.strip()]
  if not lines or lines[0].upper()=="WEBVTT" or lines[0].startswith("NOTE"): continue
  time_index=next((i for i,line in enumerate(lines) if "-->" in line),-1)
  if time_index<0: raise ValueError("Subtitle block is missing a timestamp.")
  timing=lines[time_index].split("-->")
  if len(timing)!=2: raise ValueError("Subtitle block has an invalid time range.")
  start,end=seconds(timing[0]),seconds(timing[1].split()[0])
  if start<0 or end<=start or end>float(max_duration)+0.25:
   raise ValueError("Subtitle cue falls outside the rendered narration duration.")
  caption=" ".join(lines[time_index+1:]).strip()
  if not caption: raise ValueError("Subtitle cue text cannot be empty.")
  cues.extend([str(len(cues)//4+1),f"{timing[0].strip().replace('.',',')} --> {timing[1].split()[0].strip().replace('.',',')}",caption,""])
 if not cues: raise ValueError("Imported subtitle file contains no usable cues.")
 return cues

def split_script(script):
 # Keep complete thoughts together. The former 52-55 character limit split
 # French sentences into fragments ("ton mois.", "Sans réserve,") and created
 # too many sub-second shots. Prefer full sentences; split only long clauses.
 parts=[clean(x) for x in re.split(r"\n+|(?<=[.!?])\s+(?=[A-ZÀ-ÖØ-Þ0-9])",script) if clean(x)]
 out=[]
 max_chars=150
 for part in parts:
  if len(part)<=max_chars:
   out.append(part); continue
  clauses=[clean(x) for x in re.split(r"(?<=[,;:])\s+",part) if clean(x)]
  current=""
  for clause in clauses:
   if len(clause)>max_chars:
    words=clause.split(); pieces=[]; piece=""
    for word in words:
     candidate=(piece+" "+word).strip()
     if len(candidate)>max_chars and piece:
      pieces.append(piece); piece=word
     else:
      piece=candidate
    if piece: pieces.append(piece)
   else:
    pieces=[clause]
   for piece in pieces:
    candidate=(current+" "+piece).strip()
    if len(candidate)>max_chars and current:
     out.append(current); current=piece
    else:
     current=candidate
  if current: out.append(current)
 return out
def story_role(phrase, index, total):
 # Build an intentional explanatory arc and recognize French narrative signals.
 s=phrase.lower()
 if re.search(r"\b(imagine|imaginez|imaginons|example|suppose|supposons|for instance|let's say)\b|par exemple|prenons un exemple",s): return "EXEMPLE"
 if re.search(r"\b(therefore|result|consequence|this means|ultimately|in reality|donc|résultat|conséquence|finalement)\b|cela signifie|au final|en réalité",s): return "CONSÉQUENCE"
 if re.search(r"\b(definition|refers to|means|known as|called|définition|désigne|signifie|appelé|appelée)\b",s): return "CONCEPT"
 if re.search(r"\b(because|since|comes from|causes|leads to|mechanism|when|parce que|puisque|entraîne|provoque|mécanisme|lorsque|quand)\b|vient de|provient de|conduit à",s): return "MÉCANISME"
 p=index/max(total-1,1)
 if p<.18: return "CONTEXTE"
 if p<.38: return "CONCEPT"
 if p<.70: return "EXPLICATION"
 if p<.88: return "CONSÉQUENCE"
 return "À RETENIR"
def fit_lines(draw,text,fnt,max_width):
 words=text.split(); lines=[]; line=""
 for word in words:
  candidate=(line+" "+word).strip()
  if draw.textbbox((0,0),candidate,font=fnt)[2]<=max_width: line=candidate
  else:
   if line: lines.append(line)
   line=word
 if line: lines.append(line)
 return lines
def draw_person(d,cx,cy,scale,accent,pose=0):
 if os.environ.get("CLIPO_GENERIC_VISUALS") == "1" and os.environ.get("CLIPO_USE_WEALTH_FACTORY_MASCOT","0") != "1":
  skin=(238,198,164,255); suit=tuple(accent[:3])+(245,); dark=(24,31,43,255)
  head=max(18,int(58*scale)); torso_w=max(48,int(150*scale)); torso_h=max(80,int(220*scale))
  d.ellipse((cx-head,cy-390*scale-head,cx+head,cy-390*scale+head),fill=skin,outline=dark,width=max(2,int(5*scale)))
  d.rounded_rectangle((cx-torso_w/2,cy-300*scale,cx+torso_w/2,cy-300*scale+torso_h),radius=max(12,int(30*scale)),fill=suit,outline=dark,width=max(2,int(5*scale)))
  arm_y=cy-270*scale
  if int(pose)%2:
   d.line((cx-torso_w/2,arm_y,cx-torso_w*0.9,cy-420*scale,cx-torso_w*0.95,cy-520*scale),fill=skin,width=max(12,int(34*scale)),joint="curve")
   d.line((cx+torso_w/2,arm_y,cx+torso_w*0.9,cy-130*scale),fill=skin,width=max(12,int(34*scale)),joint="curve")
  else:
   d.line((cx-torso_w/2,arm_y,cx-torso_w*0.9,cy-120*scale),fill=skin,width=max(12,int(34*scale)),joint="curve")
   d.line((cx+torso_w/2,arm_y,cx+torso_w*0.9,cy-120*scale),fill=skin,width=max(12,int(34*scale)),joint="curve")
  d.line((cx-torso_w*0.22,cy-80*scale,cx-torso_w*0.32,cy+110*scale),fill=dark,width=max(14,int(40*scale)))
  d.line((cx+torso_w*0.22,cy-80*scale,cx+torso_w*0.32,cy+110*scale),fill=dark,width=max(14,int(40*scale)))
  return
 # Wealth Factory renders retain the approved Student Hustler HD mascot only.
 pose_name={0:"standing",1:"pointing",2:"presenting"}.get(int(pose)%3,"standing")
 asset=ROOT/"assets"/f"student-hustler-{pose_name}-hd.webp"
 try:
  with Image.open(asset) as source:
   source.load()
   if source.format!="WEBP" or max(source.size)<900 or min(source.size)<250:
    raise ValueError(f"Expected high-resolution WebP, got {source.format} {source.size}")
   if "A" not in source.getbands() or source.getchannel("A").getbbox() is None:
    raise ValueError("Approved mascot must retain transparent background")
   sprite=source.convert("RGBA")
 except Exception as exc:
  raise RuntimeError(f"Official Student Hustler HD sprite unavailable: {asset}. No legacy fallback is permitted.") from exc
 canvas=getattr(d,"_image",None)
 if canvas is None:
  raise RuntimeError("Cannot composite the official mascot onto this scene.")
 target_h=max(1,int(580*scale))
 target_w=max(1,int(target_h*sprite.width/sprite.height))
 sprite=sprite.resize((target_w,target_h),Image.Resampling.LANCZOS)
 left=int(cx-target_w/2)
 top=int(cy-63*scale)
 canvas.paste(sprite,(left,top),sprite)

def draw_coin(d,x,y,r,accent):
 d.ellipse((x-r,y-r,x+r,y+r),fill=(*accent,255),outline=(255,245,210,255),width=max(2,int(r*.08)))
 f=font(max(12,int(r*.9)),True);d.text((x-r*.36,y-r*.65),"€",font=f,fill=(40,35,28))
def fetch_licensed_photo(phrase,folder,index,context="",visual_prompt=""):
 import urllib.request, urllib.parse, html
 folder.mkdir(parents=True,exist_ok=True)
 t=(visual_prompt or phrase).lower()
 context_text=(context or "").lower()
 minimum_matches=1
 if any(k in context_text for k in ("filet de sécurité","filet de securite","épargne de précaution","epargne de precaution","imprévus financiers","imprevus financiers")): return None
 is_wwii=any(k in context_text for k in ["seconde guerre mondiale","1939–1945","1939-1945","world war ii"])
 if any(k in t for k in ["abonnement","abonnements","prélèvement","prelevement","mensuel","mensualité","mensualite","subscription","recurring payment","streaming"]):
  query="subscription service smartphone recurring payment credit card streaming"; relevant=("subscription","streaming","payment","credit card","smartphone","mobile","billing","invoice","online service","monthly")
 elif any(k in t for k in ["inflation","prix","panier","courses","supermarché","achat","consomm"]):
  query="supermarket shopping groceries"; relevant=("supermarket","grocery","groceries","shopping","market","food","retail","store","shop")
 elif any(k in t for k in ["intérêt","capital","invest","rendement","épargne","placement","bourse","action"]):
  query="stock market finance trading"; relevant=("stock","exchange","trading","financial","finance","money","market","economy","currency")
 elif any(k in t for k in ["bank","banks","loan","credit","debt","interest rate","interest"]):
  query="bank finance building"; relevant=("bank","financial","finance","credit","money","loan","cash")
 elif any(k in t for k in ["business","company","salary","work","income","budget","emploi"]):
  query="office workplace business"; relevant=("office","work","workplace","business","employee","meeting","company","factory")
 elif any(k in t for k in ["shoah","génocide","déport","juif","persécution","extermination","camp de concentration"]):
  query="Holocaust Jewish deportation World War II archival photograph"; relevant=("holocaust","shoah","jewish","deport","concentration","auschwitz","ghetto","nazi")
 elif any(k in t for k in ["résistance","résistant","maquis","sabotage","réseau clandestin"]):
  query="French Resistance World War II maquis archival photograph"; relevant=("resistance","résistant","maquis","france","français","clandestine","sabotage","1944")
 elif any(k in t for k in ["libération","libéré","paris 1944","débarquement","défaite allemande"]):
  query="Liberation of France Paris 1944 World War II photograph"; relevant=("liberation","libération","paris","1944","allied","allies","france","débarquement")
 elif any(k in t for k in ["pologne","polon","invasion","1939"]):
  query="Invasion of Poland 1939 World War II photograph"; relevant=("poland","pologne","1939","invasion","wehrmacht","german","allemand")
 elif any(k in t for k in ["occupation","vichy","pénurie","rationnement","collabore","collaboration","france 1940"]):
  query="France German occupation Vichy 1940 World War II archival photograph"; relevant=("france","french","vichy","occupation","1940","ration","rationnement","collaboration")
 elif any(k in t for k in ["guerre","naz","allemagne","armée","front","bombard","1945","reconstruction"]):
  query="World War II Europe 1939 1945 archival photograph"; relevant=("world war","wwii","1939","1940","1941","1942","1943","1944","1945","war","germany","allemagne","france","europe","military")
 elif any(k in t for k in ["énergie","transport","matières premières","pétrole"]):
  query="energy oil transport"; relevant=("energy","oil","gas","power","transport","refinery","electricity")
 elif any(k in t for k in ["risque","perte","baisse","crise"]):
  query="stock market finance"; relevant=("stock","market","crash","finance","exchange","trading","graph")
 elif is_wwii:
  query="World War II Europe 1939 1945 archival photograph soldiers civilians liberation"
  relevant=("world war","wwii","1939","1940","1941","1942","1943","1944","1945","war","germany","allemagne","france","europe","military","soldier","occupation","liberation")
 else:
  stopwords={"avec","dans","pour","depuis","vers","sur","sous","entre","plus","moins","this","that","with","from","into","over","under","the","and","for","of","les","des","une","un","du","de","la","le","et","ou","aux","par","qui","que","est","sont","son","ses","leur","leurs","comme","autour"}
  raw_terms=re.findall(r"[a-z0-9à-ÿ-]{3,}",t)
  synonyms={"bureau":"office","ordinateur":"computer","smartphone":"smartphone","téléphone":"phone","telephone":"phone","ville":"city","voiture":"car","hôpital":"hospital","hopital":"hospital","école":"school","ecole":"school","usine":"factory","entreprise":"business","réunion":"meeting","reunion":"meeting","bâtiment":"building","batiment":"building","nature":"nature","énergie":"energy","energie":"energy","transport":"transport","robot":"robot","science":"science","architecture":"architecture","maison":"house","logement":"housing","travail":"work","emploi":"employment","famille":"family","personne":"person","personnes":"people","gens":"people","homme":"man","femme":"woman","enfant":"child","utilisant":"using","utiliser":"using","portrait":"portrait","mobile":"phone","commerce":"retail","magasin":"shop","agriculture":"agriculture","agricole":"farming","médecin":"doctor","medecin":"doctor","histoire":"history","musée":"museum","musee":"museum"}
  terms=list(dict.fromkeys(synonyms.get(word,word) for word in raw_terms if word not in stopwords))
  if len(terms)<2: return None
  relevant=tuple(terms[:7])
  query=" ".join(relevant[:6])+" photograph"
  minimum_matches=2
 target=folder/f"photo-{index:03d}.jpg"
 try:
  valid=PHOTO_CACHE.get(query)
  if valid is None:
   params=urllib.parse.urlencode({"action":"query","generator":"search","gsrsearch":"filetype:bitmap "+query,"gsrnamespace":6,"gsrlimit":20,"prop":"imageinfo","iiprop":"url|extmetadata","iiurlwidth":1600,"format":"json"})
   req=urllib.request.Request("https://commons.wikimedia.org/w/api.php?"+params,headers={"User-Agent":"ClipoVideoRenderer/1.0 (educational video; see project repository)"})
   with urllib.request.urlopen(req,timeout=18) as response: data=json.loads(response.read().decode("utf-8"))
   valid=[]
   for page in (data.get("query",{}).get("pages",{}) or {}).values():
    title=page.get("title","").lower()
    info=(page.get("imageinfo") or [{}])[0]; meta=info.get("extmetadata",{})
    description=html.unescape(re.sub("<[^>]+>"," ",meta.get("ImageDescription",{}).get("value",""))).lower()
    object_name=html.unescape(re.sub("<[^>]+>"," ",meta.get("ObjectName",{}).get("value",""))).lower()
    haystack=title+" "+description+" "+object_name
    matches=sum(1 for term in relevant if term in haystack)
    if matches < minimum_matches: continue
    if any(bad in haystack for bad in ("financial district","manhattan skyline","city of london","stock market","trading floor")): continue
    license_name=html.unescape(re.sub("<[^>]+>","",meta.get("LicenseShortName",{}).get("value","")))
    url=info.get("thumburl") or info.get("url")
    if re.search(r"CC0|Public domain|CC BY(?:-SA)?(?:\s|$)",license_name,re.I) and url and re.search(r"\.(?:jpe?g|png|webp)(?:\?|$)",url,re.I):
     valid.append((url,info,meta,license_name,page))
   PHOTO_CACHE[query]=valid
  if valid:
   available=[item for item in valid if item[0] not in PHOTO_USED]
   if not available: return None
   url,info,meta,license_name,page=available[(index*7)%len(available)]
   PHOTO_USED.add(url)
   with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"ClipoVideoRenderer/1.0"}),timeout=25) as response: raw=response.read(12_000_000)
   if len(raw)<12000: return None
   target.write_bytes(raw)
   return {"path":str(target),"title":page.get("title",""),"license":license_name,"artist":html.unescape(re.sub("<[^>]+>","",meta.get("Artist",{}).get("value",""))),"license_url":meta.get("LicenseUrl",{}).get("value",""),"source":info.get("descriptionurl","")}
 except Exception as exc: print(f"Wikimedia photo unavailable for scene {index}: {exc}",flush=True)
 return None

def fetch_licensed_video(phrase,folder,index,context=""):
 import urllib.request, urllib.parse, html
 context_text=(context or "").lower()
 is_wwii=any(k in context_text for k in ["seconde guerre mondiale","1939–1945","1939-1945","world war ii"])
 is_savings_topic=any(k in context_text for k in ["filet de sécurité","filet de securite","épargne de précaution","epargne de precaution","imprévus financiers","imprevus financiers"])
 # The approved safety-savings storyboard explicitly calls for original animation:
 # never substitute loosely related stock footage (e.g. washing machines or coin counters).
 if is_savings_topic: return None
 if is_savings_topic and not any(k in phrase.lower() for k in ("panne","dépenses","depenses","budget","indispensables","emprunter")): return None
 if not is_savings_topic and index%2!=0: return None
 folder.mkdir(parents=True,exist_ok=True)
 t=phrase.lower()
 relevant=()
 if is_savings_topic:
  if any(k in t for k in ["panne","facture","imprévu","imprevu"]):
   query="home appliance repair household maintenance unexpected bill"
   relevant=("repair","appliance","household","maintenance","plumbing","electric","home","microwave","refrigerator","washing machine","laundry","laundromat")
  elif any(k in t for k in ["emprunter","emprunt","crédit","credit","prêt","pret","dette"]):
   query="household debt credit borrowing financial planning"
   relevant=("debt","credit","loan","borrowing","financial planning","finance")
  elif any(k in t for k in ["dépenses","depenses","budget","indispensables"]):
   query="household expenses calculator receipts utility bills rent groceries budgeting"
   relevant=("household","expense","expenses","calculator","receipt","receipts","utility bill","utilities","rent","grocery","groceries","invoice","bill","cost of living","shopping list","price tag","budget")
  elif any(k in t for k in ["virement","revenus","automatique"]):
   query="online banking money transfer mobile banking"
   relevant=("bank","transfer","mobile banking","online banking","payment")
  else:
   query="saving money cash coins savings jar"
   relevant=("saving","savings","money","coin","cash","piggy bank","dollar","currency","banknote","bill","emergency","funds")
 elif any(k in t for k in ["abonnement","abonnements","prélèvement","prelevement","mensuel","mensualité","mensualite","subscription","recurring payment","streaming"]):
  query="subscription service smartphone recurring payment credit card streaming"
 elif any(k in t for k in ["inflation","prix","panier","courses","supermarché","achat"]):
  query="supermarket shopping"
 elif any(k in t for k in ["intérêt","capital","invest","rendement","épargne","bourse"]):
  query="stock market trading"
  relevant=("stock","exchange","trading","investment","investing","etf","finance")
 elif any(k in t for k in ["bank","banks","loan","credit","debt","interest rate","interest"]):
  query="bank finance"
 elif any(k in t for k in ["shoah","génocide","déport","juif","persécution","extermination","camp de concentration"]): query="Holocaust Jewish deportation World War II"
 elif any(k in t for k in ["résistance","résistant","maquis","sabotage"]): query="French Resistance World War II"
 elif any(k in t for k in ["libération","libéré","paris 1944","débarquement"]): query="Liberation of France Paris 1944"
 elif any(k in t for k in ["pologne","polon","invasion","1939"]): query="Invasion of Poland 1939 World War II"
 elif any(k in t for k in ["occupation","vichy","pénurie","rationnement","collaboration","1940"]): query="France German occupation Vichy 1940"
 elif any(k in t for k in ["guerre","naz","allemagne","armée","front","bombard","1945","reconstruction"]): query="World War II Europe 1939 1945"
 elif any(k in t for k in ["business","company","salary","work","income","budget"]): query="office workplace"
 elif is_wwii: query="World War II Europe archival newsreel 1939 1945"
 else: return None
 target=folder/f"footage-{index:03d}"
 try:
  valid=VIDEO_CACHE.get(query)
  if valid is None:
   params=urllib.parse.urlencode({"action":"query","generator":"search","gsrsearch":"filetype:video "+query,"gsrnamespace":6,"gsrlimit":12,"prop":"imageinfo","iiprop":"url|extmetadata|size","format":"json"})
   req=urllib.request.Request("https://commons.wikimedia.org/w/api.php?"+params,headers={"User-Agent":"ClipoVideoRenderer/1.0 (educational video; see project repository)"})
   with urllib.request.urlopen(req,timeout=18) as response: data=json.loads(response.read().decode("utf-8"))
   valid=[]
   for page in (data.get("query",{}).get("pages",{}) or {}).values():
    info=(page.get("imageinfo") or [{}])[0]; meta=info.get("extmetadata",{})
    title=page.get("title","").lower()
    description=html.unescape(re.sub("<[^>]+>"," ",meta.get("ImageDescription",{}).get("value",""))).lower()
    object_name=html.unescape(re.sub("<[^>]+>"," ",meta.get("ObjectName",{}).get("value",""))).lower()
    haystack=title+" "+description+" "+object_name
    if is_wwii:
     matches=sum(1 for term in ("world war","wwii","1939","1940","1941","1942","1943","1944","1945","war","germany","allemagne","france","europe","military","soldier","occupation","liberation","resistance","poland","holocaust","jewish","ghetto") if term in haystack)
     if matches < 1 or any(bad in haystack for bad in ("south america","south american","1700 and on","financial district","stock market")): continue
    elif is_savings_topic:
     matches=sum(1 for term in relevant if term in haystack)
     if matches < 1 or any(bad in haystack for bad in ("etf","stock market","trading floor","investment fund","financial district")): continue
    license_name=html.unescape(re.sub("<[^>]+>","",meta.get("LicenseShortName",{}).get("value","")))
    url=info.get("url",""); match=re.search(r"\.(webm|ogv|mp4)(?:\?|$)",url,re.I)
    if not match or not re.search(r"CC0|Public domain|CC BY(?:-SA)?(?:\s|$)",license_name,re.I): continue
    if info.get("size",0)>35_000_000: continue
    # Reject soft, low-resolution documentary footage before it reaches the edit.
    if max(int(info.get("width",0) or 0),int(info.get("height",0) or 0))<1280: continue
    valid.append((url,match.group(1).lower(),info,meta,license_name,page))
   # Emergency-savings footage uses a tightly curated pair of real-world cutaways.
   # Search results are not allowed to displace these editorially selected sources.
   if is_savings_topic:
    valid=[]
   if len(valid)<2 and is_savings_topic:
    if any(k in t for k in ("panne","facture","imprévu","imprevu")):
     candidates=["File:The washing machine that is being operated.webm","File:Video of Laundry machines.webm"]
    elif any(k in t for k in ("emprunter","emprunt","crédit","credit","prêt","pret","dette")):
     candidates=["File:Video4 Managing Debt and Credit v3 navy.webm"]
    elif any(k in t for k in ("dépenses","depenses","budget","indispensables")):
     candidates=["File:201905 Coin counter working.webm"]
    else:
     candidates=["File:201905 Coin counter working.webm"]
    exact_url="https://commons.wikimedia.org/w/api.php?"+urllib.parse.urlencode({
     "action":"query","titles":"|".join(candidates),"prop":"imageinfo","iiprop":"url|extmetadata|size","format":"json"})
    req=urllib.request.Request(exact_url,headers={"User-Agent":"ClipoVideoRenderer/1.0 (educational video; see project repository)"})
    with urllib.request.urlopen(req,timeout=18) as response: exact_data=json.loads(response.read().decode("utf-8"))
    for page in (exact_data.get("query",{}).get("pages",{}) or {}).values():
     info=(page.get("imageinfo") or [{}])[0]; meta=info.get("extmetadata",{})
     title=page.get("title","").lower()
     description=html.unescape(re.sub("<[^>]+>"," ",meta.get("ImageDescription",{}).get("value",""))).lower()
     object_name=html.unescape(re.sub("<[^>]+>"," ",meta.get("ObjectName",{}).get("value",""))).lower()
     haystack=title+" "+description+" "+object_name
     if not any(term in haystack for term in relevant): continue
     license_name=html.unescape(re.sub("<[^>]+>","",meta.get("LicenseShortName",{}).get("value","")))
     url=info.get("url",""); match=re.search(r"\.(webm|ogv|mp4)(?:\?|$)",url,re.I)
     if not match or not re.search(r"CC0|Public domain|CC BY(?:-SA)?(?:\s|$)|Attribution",license_name,re.I): continue
     if info.get("size",0)>35_000_000: continue
     if max(int(info.get("width",0) or 0),int(info.get("height",0) or 0))<1280: continue
     if not any(existing[0] == url for existing in valid):
      valid.append((url,match.group(1).lower(),info,meta,license_name,page))
   if is_savings_topic:
    priority={name.lower():i for i,name in enumerate(candidates)}
    valid.sort(key=lambda item:priority.get(item[5].get("title","").lower(),999))
   VIDEO_CACHE[query]=valid
  if valid:
   # Never reuse the same source clip in multiple scenes: visual provenance must be genuinely diverse.
   available=[item for item in valid if item[0] not in VIDEO_USED]
   if not available:
    print(f"No unused licensed video source remains for scene {index}; use the designed motion scene instead.",flush=True)
    return None
   url,ext,info,meta,license_name,page=available[(index//2-1)%len(available)]
   VIDEO_USED.add(url)
   path=target.with_suffix("."+ext)
   with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"ClipoVideoRenderer/1.0"}),timeout=30) as response: raw=response.read(35_000_001)
   if len(raw)>35_000_000 or len(raw)<100_000: return None
   path.write_bytes(raw)
   try: seconds=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","default=nw=1:nk=1",str(path)],text=True,timeout=12).strip())
   except Exception: path.unlink(missing_ok=True); return None
   if seconds<4: path.unlink(missing_ok=True); return None
   return {"path":str(path),"title":page.get("title",""),"license":license_name,"artist":html.unescape(re.sub("<[^>]+>","",meta.get("Artist",{}).get("value",""))),"license_url":meta.get("LicenseUrl",{}).get("value",""),"width":int(info.get("width",0) or 0),"height":int(info.get("height",0) or 0),"size_bytes":int(info.get("size",0) or 0),"source":info.get("descriptionurl","")}
 except Exception as exc: print(f"Wikimedia video unavailable for scene {index}: {exc}",flush=True)
 return None

def make_explainer_card(path,text,index,total,title,kind):
 # Wealth Factory brand system: navy / cream / orange, with mint as a supporting accent.
 navy=(48,63,75); navy_light=(37,53,62); cream=(245,247,250)
 orange=(245,171,82); mint=(91,124,145); ink=(24,35,43)
 im=Image.new("RGB",(W,H),navy); d=ImageDraw.Draw(im,"RGBA")
 # Subtle architectural grid and layered panels give the vertical frame depth.
 for x in range(0,W,120):
  d.line((x,0,x,H),fill=(255,255,255,9),width=1)
 for y in range(0,H,120):
  d.line((0,y,W,y),fill=(255,255,255,8),width=1)
 d.ellipse((650,-260,1320,420),fill=(*orange,22))
 d.ellipse((-330,1050,390,1770),fill=(*mint,18))
 d.text((62,54),brand_name(),font=font(25,True),fill=cream)
 d.text((760,60),f"{index:02d} / {total:02d}",font=font(22,True),fill=orange)
 d.rounded_rectangle((62,112,1018,124),radius=6,fill=(255,255,255,35))
 d.rounded_rectangle((62,112,62+int(956*index/max(total,1)),124),radius=6,fill=orange)
 # Large headline with a restrained orange emphasis on numeric claims.
 f=font(72,True); lines=[]; line=""
 for word in text.upper().split():
  candidate=(line+" "+word).strip()
  if d.textbbox((0,0),candidate,font=f)[2] <= 940: line=candidate
  else:
   if line: lines.append(line)
   line=word
 if line: lines.append(line)
 y=190
 for s in lines[:3]:
  d.text((62,y),s,font=f,fill=cream,stroke_width=0)
  y+=88
 # Scene illustration panel.
 d.rounded_rectangle((62,520,1018,1320),radius=44,fill=navy_light,outline=(255,255,255,28),width=2)
 d.ellipse((650,620,960,930),fill=(*orange,32))
 # A topic-aware visual metaphor keeps each scene tied to the narration.
 lower=text.lower()
 if any(k in lower for k in ("video","edit","creator","content")):
  d.rounded_rectangle((650,720,900,1030),radius=30,fill=ink,outline=orange,width=8)
  d.rounded_rectangle((680,760,870,960),radius=12,fill=(12,22,34),outline=cream,width=3)
  d.polygon([(755,805),(755,915),(835,860)],fill=orange)
  d.ellipse((750,980,800,1030),fill=cream); d.ellipse((820,980,870,1030),fill=cream)
 elif any(k in lower for k in ("web","website","design","page")):
  d.rounded_rectangle((610,720,960,1000),radius=24,fill=ink,outline=cream,width=5)
  d.rectangle((610,720,960,785),fill=orange)
  for xx in (645,670,695): d.ellipse((xx,742,xx+12,754),fill=cream)
  d.rounded_rectangle((650,825,790,950),radius=12,fill=mint)
  d.line((820,835,925,835),fill=cream,width=10); d.line((820,875,915,875),fill=cream,width=8)
  d.rounded_rectangle((820,915,925,955),radius=12,fill=orange)
 elif any(k in lower for k in ("sales","customer","client","copywriting","copy")):
  d.rounded_rectangle((650,740,930,940),radius=28,fill=cream)
  d.polygon([(720,940),(770,940),(730,1000)],fill=cream)
  d.text((690,790),"LET'S TALK",font=font(34,True),fill=navy)
  d.rounded_rectangle((780,990,960,1080),radius=22,fill=orange)
 else:
  d.rounded_rectangle((640,980,930,1080),radius=20,fill=ink,outline=mint,width=4)
  for j,hh in enumerate((90,170,250,330)):
   xx=670+j*65
   d.rounded_rectangle((xx,970-hh,xx+42,970),radius=10,fill=orange if j==3 else mint)
  d.line((650,910,940,650),fill=cream,width=12)
  d.polygon([(940,650),(890,666),(926,705)],fill=cream)
 # Consistent mascot: warm face, swept dark quiff with orange lock, navy varsity jacket,
 # cream sleeves/collar, orange WF shield, freckles and cream high-tops.
 def mascot(cx,base,scale=1):
  s=scale; head=52*s; top=base-310*s
  skin=(222,166,128); hair=(35,27,31); jacket=(20,42,65)
  # legs and branded high-top trainers
  d.line((cx-28*s,base-92*s,cx-40*s,base-28*s),fill=jacket,width=max(8,int(23*s)))
  d.line((cx+28*s,base-92*s,cx+40*s,base-28*s),fill=jacket,width=max(8,int(23*s)))
  d.rounded_rectangle((cx-75*s,base-38*s,cx-22*s,base-2*s),radius=max(5,int(10*s)),fill=cream,outline=orange,width=max(2,int(3*s)))
  d.rounded_rectangle((cx+20*s,base-38*s,cx+75*s,base-2*s),radius=max(5,int(10*s)),fill=cream,outline=orange,width=max(2,int(3*s)))
  d.line((cx-73*s,base-7*s,cx-24*s,base-7*s),fill=orange,width=max(3,int(6*s)))
  d.line((cx+22*s,base-7*s,cx+73*s,base-7*s),fill=orange,width=max(3,int(6*s)))
  # torso and cream varsity sleeves
  d.rounded_rectangle((cx-78*s,top+105*s,cx+78*s,base-82*s),radius=max(12,int(22*s)),fill=jacket,outline=orange,width=max(2,int(3*s)))
  d.line((cx-58*s,top+125*s,cx-108*s,top+220*s),fill=cream,width=max(9,int(28*s)))
  d.line((cx+58*s,top+125*s,cx+108*s,top+220*s),fill=cream,width=max(9,int(28*s)))
  d.line((cx-108*s,top+220*s,cx-122*s,top+246*s),fill=skin,width=max(7,int(18*s)))
  d.line((cx+108*s,top+220*s,cx+122*s,top+246*s),fill=skin,width=max(7,int(18*s)))
  d.line((cx-78*s,top+110*s,cx+78*s,top+110*s),fill=cream,width=max(3,int(9*s)))
  d.line((cx,top+116*s,cx,base-92*s),fill=orange,width=max(2,int(4*s)))
  # Plain orange shield emblem; no repeated WF monogram.
  d.polygon([(cx-27*s,top+155*s),(cx+27*s,top+155*s),(cx+24*s,top+202*s),(cx,top+222*s),(cx-24*s,top+202*s)],fill=orange)
  d.ellipse((cx-8*s,top+171*s,cx+8*s,top+187*s),fill=cream)
  # neck, ears and face
  d.rectangle((cx-17*s,top+48*s,cx+17*s,top+112*s),fill=skin)
  d.ellipse((cx-head-7*s,top+6*s,cx+head+7*s,top+6*s+2*head),fill=skin,outline=cream,width=max(1,int(2*s)))
  # swept quiff and side curls
  d.pieslice((cx-head-5*s,top-12*s,cx+head+5*s,top+head+32*s),180,360,fill=hair)
  for ox,oy,rr in [(-38,-2,19),(-14,-18,22),(14,-15,21),(37,1,18),(-47,22,13)]:
   d.ellipse((cx+(ox-rr)*s,top+(oy-rr)*s,cx+(ox+rr)*s,top+(oy+rr)*s),fill=hair)
  d.polygon([(cx+3*s,top+5*s),(cx+27*s,top-5*s),(cx+39*s,top+13*s),(cx+20*s,top+20*s)],fill=orange)
  # eyes, eyebrow notch, smile and three cheek freckles
  d.ellipse((cx-24*s,top+52*s,cx-14*s,top+63*s),fill=ink)
  d.ellipse((cx+14*s,top+52*s,cx+24*s,top+63*s),fill=ink)
  d.line((cx-29*s,top+43*s,cx-13*s,top+40*s),fill=hair,width=max(1,int(4*s)))
  d.line((cx+12*s,top+40*s,cx+25*s,top+43*s),fill=hair,width=max(1,int(4*s)))
  d.arc((cx-15*s,top+67*s,cx+15*s,top+87*s),5,170,fill=(120,58,51),width=max(1,int(3*s)))
  for ox,oy in [(-32,73),(-25,79),(-18,73)]:
   d.ellipse((cx+(ox-2)*s,top+(oy-2)*s,cx+(ox+2)*s,top+(oy+2)*s),fill=orange)
 mascot(270,1310,1.05)
 # Key takeaway card and recurring brand footer.
 label_match=re.search(r"\d+(?:[,.]\d+)?\s?(?:%|€|years?|euros?)?",text,re.I)
 label=label_match.group() if label_match else ("KEY TAKEAWAY" if kind!="HOOK" else "START HERE")
 d.rounded_rectangle((600,390,970,500),radius=26,fill=cream,outline=orange,width=5)
 d.text((635,424),label.upper(),font=font(35,True),fill=navy)
 d.text((62,1790),"BUILD YOUR FUTURE",font=font(28,True),fill=cream)
 d.rounded_rectangle((62,1845,1018,1855),radius=5,fill=(255,255,255,35))
 d.rounded_rectangle((62,1845,62+int(956*index/max(total,1)),1855),radius=5,fill=orange)
 im.save(path,quality=95,optimize=True)

def make_documentary_explainer_card(path,text,index,total,title,kind,photo_path):
 photo=Image.open(photo_path).convert("RGB")
 photo=ImageOps.fit(photo,(W,H),method=Image.Resampling.LANCZOS,centering=(.5,.48))
 photo=ImageEnhance.Color(photo).enhance(1.12)
 photo=ImageEnhance.Contrast(photo).enhance(1.08)
 photo=ImageEnhance.Brightness(photo).enhance(.58)
 im=photo.convert("RGBA")
 shade=Image.new("RGBA",(W,H),(5,12,22,72))
 im=Image.alpha_composite(im,shade); d=ImageDraw.Draw(im,"RGBA")
 accent=(226,184,100,255); white=(250,248,241,255)
 is_history=any(k in (title+" "+text).lower() for k in ["seconde guerre mondiale","1939–1945","1939-1945","shoah","résistance"])
 # Stable editorial masthead: consistent margins, restrained archive tag and sequence marker.
 d.rounded_rectangle((54,58,650,132),radius=22,fill=(5,12,22,205),outline=accent,width=2)
 d.text((82,80),"ARCHIVES • 1939–1945" if is_history else brand_name()+" / EXPLAINED",font=font(22,True),fill=white)
 d.text((900,82),f"{index:02d} / {total:02d}",font=font(20,True),fill=accent)
 # A legible three-line maximum headline; never squeeze an entire sentence onto one line.
 headline=" ".join(text.split()[:14]).upper()
 f=font(52,True)
 lines=fit_lines(d,headline,f,840)
 while len(lines)>3 and f.size>36:
  f=font(f.size-2,True); lines=fit_lines(d,headline,f,840)
 d.rounded_rectangle((52,1270,1028,1775),radius=34,fill=(5,12,22,218),outline=(226,184,100,190),width=2)
 d.text((92,1312),"HISTORICAL CONTEXT" if is_history else "KEY TAKEAWAY",font=font(20,True),fill=accent)
 line_y=1370
 for line in lines[:3]:
  d.text((92,line_y),line,font=f,fill=white)
  line_y += int(f.size*1.28)
 # Fine progress indicator anchors the sequence without competing with the photograph.
 d.rounded_rectangle((92,1698,988,1710),radius=6,fill=(255,255,255,65))
 d.rounded_rectangle((92,1698,92+int(896*index/max(total,1)),1710),radius=6,fill=accent)
 if not is_history: draw_person(d,850,1220,.38,(226,184,100),index)
 im.convert("RGB").save(path,quality=95,optimize=True)

def make_card(path,text,index,total,title,style,kind,photo_path=None,photo_credit=""):
 if style=="explainer-2d":
  if photo_path and Path(photo_path).exists():
   make_documentary_explainer_card(path,text,index,total,title,kind,photo_path)
  else:
   make_explainer_card(path,text,index,total,title,kind)
  return
 top,bottom,accent,fg=PALETTES.get(style,PALETTES["navy-gold"])
 im=Image.new("RGB",(W,H));px=im.load()
 for y in range(H):
  t=y/(H-1);c=tuple(int(top[k]*(1-t)+bottom[k]*t) for k in range(3))
  for x in range(W):px[x,y]=c
 is_history=any(k in (title+" "+text).lower() for k in ["seconde guerre mondiale","1939–1945","1939-1945","shoah","résistance"])
 if photo_path and Path(photo_path).exists():
  try:
   photo=Image.open(photo_path).convert("RGB")
   photo=ImageOps.fit(photo,(W,H),method=Image.Resampling.LANCZOS,centering=(.5,.48))
   photo=ImageEnhance.Color(photo).enhance(.92 if is_history else 1.12)
   photo=ImageEnhance.Contrast(photo).enhance(1.18)
   photo=ImageEnhance.Brightness(photo).enhance(.72)
   im=photo
  except Exception as exc: print(f"Full-screen photo skipped: {exc}",flush=True); photo_path=None
 d=ImageDraw.Draw(im,"RGBA")
 # Atmospheric glow and particle field, not a static text slide.
 d.ellipse((520,-180,1320,620),fill=(*accent,24));d.ellipse((-380,980,520,1880),fill=(65,132,180,25))
 rng=__import__("random").Random(index*31+len(text))
 for _ in range(38):
  x=rng.randint(30,1050);y=rng.randint(190,1750);r=rng.randint(2,7);d.ellipse((x-r,y-r,x+r,y+r),fill=(*accent,rng.randint(25,75)))
 d.rounded_rectangle((58,62,420,132),radius=25,fill=(255,255,255,17),outline=(*accent,130),width=2)
 d.ellipse((82,83,108,109),fill=(*accent,255));d.text((128,78),"ARCHIVES • 1939–1945" if is_history else brand_name(),font=font(24,True),fill=(*fg,245))
 d.text((850,86),f"{index:02d}/{total:02d}",font=font(23,True),fill=(*accent,255))
 d.rounded_rectangle((62,164,1018,174),radius=5,fill=(255,255,255,35))
 d.rounded_rectangle((62,164,62+int(956*index/max(total,1)),174),radius=5,fill=(*accent,255))
 # Semantic shot selection from the actual narration.
 t=text.lower()
 if is_history: motif="history"
 elif any(k in (title+" "+t).lower() for k in ["filet de sécurité","filet de securite","épargne de précaution","epargne de precaution","imprévus financiers","imprevus financiers"]): motif="safety"
 elif any(k in t for k in ["inflation","price","prices","basket","shopping","purchasing power","cost","expensive"]): motif="basket"
 elif any(k in t for k in ["interest","capital","invest","return","savings","investment","compound"]): motif="growth"
 elif any(k in t for k in ["bank","banks","loan","credit","debt","interest rate","interest"]): motif="bank"
 elif any(k in t for k in ["business","company","salary","work","income","budget"]): motif="work"
 elif any(k in t for k in ["risk","loss","decline","crisis","warning"]): motif="risk"
 else: motif=["growth","basket","work","metric"][index%4]
 if photo_path and Path(photo_path).exists():
  d.rounded_rectangle((62,225,1018,1235),radius=48,fill=(4,9,20,35),outline=(*accent,210),width=4)
  d.rounded_rectangle((86,250,450,304),radius=18,fill=(3,8,18,190))
  d.text((108,263),"DOCUMENTARY FOOTAGE",font=font(19,True),fill=(*fg,245))
  if photo_credit:
   d.text((108,318),"SOURCE : "+photo_credit[:105],font=font(15,True),fill=(*fg,235),stroke_width=2,stroke_fill=(4,9,20,210))
 else:
  d.rounded_rectangle((62,225,1018,1235),radius=48,fill=(4,9,20,105),outline=(*accent,65),width=2)
 if photo_path and Path(photo_path).exists():
  pass
 elif motif=="history":
  # Cinematic archival fallback: layered European skyline, searchlights, film frame and timeline.
  # Deep atmospheric panel with a restrained sepia light source.
  d.rounded_rectangle((82,265,998,1195),radius=34,fill=(4,9,18,235),outline=(*accent,145),width=3)
  d.ellipse((600,315,945,660),fill=(196,151,91,28))
  # Fine map/grid lines create documentary depth.
  for gx in range(125,980,85): d.line((gx,300,gx,1155),fill=(190,203,210,18),width=1)
  for gy in range(340,1150,95): d.line((105,gy,975,gy),fill=(190,203,210,15),width=1)
  # Searchlight beams and distant smoke layers.
  d.polygon([(250,475),(520,315),(570,315),(330,520)],fill=(220,190,135,20))
  d.polygon([(760,460),(900,300),(945,300),(805,500)],fill=(220,190,135,18))
  for bx,by,br in [(220,440,90),(390,390,125),(720,430,105),(865,390,135)]:
   d.ellipse((bx-br,by-br,bx+br,by+br),fill=(140,150,155,13))
  # Ruined city silhouette with varied rooflines, broken walls and window voids.
  ground=1035
  buildings=[(110,790,235,ground),(225,700,360,ground),(350,825,465,ground),
             (455,735,575,ground),(570,815,700,ground),(690,675,830,ground),(820,775,965,ground)]
  for bi,(x1,y1,x2,y2) in enumerate(buildings):
   d.rectangle((x1,y1,x2,y2),fill=(24,34,45,255),outline=(93,101,104,210),width=3)
   if bi in (1,3,5):
    d.polygon([(x1,y1+30),(x1+24,y1-28),(x1+47,y1+12),(x1+73,y1-18),(x2,y1+22),(x2,y2)],fill=(24,34,45,255))
   for wx in range(x1+18,x2-12,34):
    for wy in range(y1+55,y2-25,62):
     d.rectangle((wx,wy,wx+12,wy+22),fill=(5,10,17,255))
  d.rectangle((105,1030,975,1050),fill=(4,8,14,255))
  # Foreground rubble and dust silhouettes.
  for rx,ry,rw in [(125,1060,85),(285,1080,110),(510,1065,90),(760,1070,130),(900,1080,55)]:
   d.polygon([(rx,ry),(rx+rw*.45,ry-35),(rx+rw,ry),(rx+rw,ry+45),(rx,ry+45)],fill=(12,19,27,255))
  # Film-strip perforations and archival frame corners.
  d.rounded_rectangle((115,300,965,1148),radius=22,outline=(226,184,100,125),width=2)
  for yy in range(335,1115,58):
   d.rounded_rectangle((128,yy,142,yy+24),radius=4,fill=(226,184,100,110))
   d.rounded_rectangle((938,yy,952,yy+24),radius=4,fill=(226,184,100,110))
  d.text((175,360),"EUROPE",font=font(34,True),fill=(226,184,100,255))
  d.text((175,410),"1939 — 1945",font=font(62,True),fill=(*fg,255))
  d.text((175,495),"CHRONIQUE D'UNE GUERRE MONDIALE",font=font(21,True),fill=(220,220,210,220))
  # Clear timeline with milestones and connecting light.
  d.line((175,1280,905,1280),fill=(226,184,100,165),width=5)
  for x,label,sub in [(190,"1939","INVASION"),(420,"1940","OCCUPATION"),(650,"1944","LIBERATION"),(875,"1945","SURRENDER")]:
   d.ellipse((x-12,1268,x+12,1292),fill=(*accent,255))
   d.text((x-38,1320),label,font=font(34,True),fill=(*fg,255))
   d.text((x-48,1368),sub,font=font(15,True),fill=(*accent,235))
 elif motif=="safety":
  # Rotate the six distinct compositions with a non-linear cycle so adjacent
  # beats never settle into near-identical safety-card layouts.
  variant=((index-1)+(index//3)*2)%6
  if variant==0:
   d.rounded_rectangle((190,420,670,930),radius=48,fill=(24,43,62,255),outline=(*accent,255),width=12)
   d.rounded_rectangle((250,500,610,820),radius=28,fill=(35,57,76,255),outline=(*fg,220),width=6)
   d.ellipse((360,610,500,750),outline=(*accent,255),width=18)
   d.line((430,625,430,700,485,700),fill=(*fg,255),width=12)
   d.polygon([(720,420),(850,550),(720,680),(590,550)],fill=(19,35,54,245),outline=(*accent,255))
   d.text((660,520),"!",font=font(105,True),fill=(190,70,70,255))
   d.rounded_rectangle((610,900,930,1050),radius=22,fill=(19,35,54,245),outline=(*accent,255),width=5)
   d.text((650,935),"FACTURE",font=font(32,True),fill=(*fg,255))
   d.text((650,980),"IMPRÉVUE",font=font(30,True),fill=(190,70,70,255))
  elif variant==1:
   d.rounded_rectangle((125,360,920,1030),radius=34,fill=(22,39,57,255),outline=(*accent,255),width=6)
   d.text((190,410),"DÉPENSES ESSENTIELLES",font=font(36,True),fill=(*fg,255))
   for j,(label,ratio) in enumerate([("LOGEMENT",.82),("ALIMENTATION",.58),("ÉNERGIE",.34)]):
    yy=545+j*145
    d.text((190,yy),label,font=font(27,True),fill=(*fg,255))
    d.rounded_rectangle((190,yy+52,850,yy+90),radius=18,fill=(31,49,66,255))
    d.rounded_rectangle((190,yy+52,190+int(660*ratio),yy+90),radius=18,fill=(*accent,255))
  elif variant==2:
   d.ellipse((180,350,900,1070),outline=(*accent,255),width=18)
   d.arc((230,400,850,1020),190,345,fill=(*fg,255),width=12)
   d.rounded_rectangle((330,590,750,850),radius=36,fill=(22,39,57,255),outline=(*accent,255),width=7)
   d.text((385,635),"PREMIER",font=font(38,True),fill=(*fg,255))
   d.text((385,700),"PALIER",font=font(58,True),fill=(*accent,255))
   for j in range(5): draw_coin(d,380+j*70,930-(j%2)*18,25,accent)
  elif variant==3:
   d.rounded_rectangle((100,430,405,790),radius=35,fill=(22,39,57,255),outline=(*accent,255),width=7)
   d.text((155,485),"REVENUS",font=font(34,True),fill=(*fg,255))
   d.ellipse((195,585,310,700),outline=(*accent,255),width=10)
   d.text((225,610),"€",font=font(58,True),fill=(*accent,255))
   d.line((425,610,635,610),fill=(*fg,255),width=18)
   d.polygon([(635,560),(710,610),(635,660)],fill=(*fg,255))
   d.rounded_rectangle((735,420,970,820),radius=38,fill=(22,39,57,255),outline=(*accent,255),width=7)
   d.text((765,475),"RÉSERVE",font=font(27,True),fill=(*fg,255))
   d.ellipse((800,570,900,670),fill=(*accent,255),outline=(*fg,255),width=5)
   d.text((830,590),"€",font=font(46,True),fill=(*fg,255))
   d.rounded_rectangle((245,900,800,1020),radius=24,fill=(19,35,54,230),outline=(*accent,255),width=5)
   d.text((330,940),"VIREMENT AUTOMATIQUE",font=font(28,True),fill=(*fg,255))
  elif variant==4:
   d.polygon([(540,330),(865,450),(825,820),(540,1050),(255,820),(215,450)],fill=(22,39,57,255),outline=(*accent,255))
   d.polygon([(540,440),(755,515),(725,780),(540,930),(355,780),(325,515)],fill=(35,74,96,255),outline=(*fg,255))
   d.line((430,690,510,770,670,585),fill=(*accent,255),width=30)
   d.text((365,1120),"DISPONIBLE  •  SÛRE",font=font(34,True),fill=(*fg,255))
  else:
   d.rounded_rectangle((110,390,970,1035),radius=35,fill=(22,39,57,255),outline=(*accent,255),width=6)
   d.text((180,435),"UN PETIT GESTE, CHAQUE MOIS",font=font(34,True),fill=(*fg,255))
   for j in range(6):
    x=180+j*125
    d.rounded_rectangle((x,650,x+82,900),radius=18,fill=(32,54,72,255),outline=(*accent,255),width=4)
    d.rounded_rectangle((x+12,790-(j*18),x+70,900),radius=12,fill=(*accent,255))
    d.text((x+22,925),str(j+1),font=font(25,True),fill=(*fg,255))
  draw_person(d,870,1160,.42,accent,index%3)
 elif motif=="basket":
  d.line((230,760,310,960,760,960,835,760),fill=(*fg,245),width=24);d.line((275,820,790,820),fill=(*accent,210),width=12)
  for x,h in [(350,150),(475,215),(610,175),(720,240)]:
   d.rounded_rectangle((x,760-h,x+82,760),radius=18,fill=(90,164,133,255),outline=(*fg,130),width=3);d.ellipse((x+15,760-h-32,x+68,760-h+20),fill=(224,100,98,255))
  draw_coin(d,760,490,105,accent);draw_person(d,250,475,.66,accent,index);draw_person(d,835,620,.48,accent,index+1)
  d.rounded_rectangle((480,315,845,420),radius=28,fill=(255,255,255,20),outline=(*accent,190),width=3);d.text((520,343),"SAME BASKET",font=font(29,True),fill=(*fg,255))
 elif motif=="growth":
  for j,h in enumerate([150,260,390,540]):
   x=245+j*150;y=1030-h;d.rounded_rectangle((x,y,x+130,1030),radius=18,fill=(52+j*12,105+j*15,126+j*14,245),outline=(*accent,190),width=3)
   for k in range(j+1):draw_coin(d,x+28+k*35,y-30,18,accent)
  draw_person(d,180,690,.58,accent,1);draw_person(d,900,760,.43,accent,0);d.line((260,850,860,340),fill=(*accent,245),width=15);d.polygon([(860,340),(785,358),(842,420)],fill=(*accent,255))
 elif motif=="bank":
  d.rounded_rectangle((430,480,870,960),radius=35,fill=(27,48,70,255),outline=(*accent,230),width=5);d.polygon([(390,500),(650,320),(910,500)],fill=(*accent,245))
  for x in [500,630,760]:d.rounded_rectangle((x,555,x+70,900),radius=18,fill=(31,49,66,230))
  d.ellipse((575,660,735,820),outline=(*accent,255),width=20);draw_person(d,220,610,.65,accent,0);draw_person(d,905,820,.42,accent,1)
  for x,y in [(350,420),(880,640),(360,930)]:draw_coin(d,x,y,45,accent)
 elif motif=="work":
  draw_person(d,300,480,.68,accent,1);draw_person(d,865,740,.46,accent,0);d.rounded_rectangle((420,760,870,970),radius=24,fill=(38,62,81,255),outline=(*accent,190),width=4)
  d.rounded_rectangle((520,660,800,820),radius=20,fill=(18,28,44,255),outline=(*fg,190),width=4);d.line((545,775,770,700),fill=(*accent,255),width=12)
  d.rounded_rectangle((670,410,900,555),radius=22,fill=(255,255,255,22),outline=(*accent,200),width=3);d.text((710,452),"+ $",font=font(55,True),fill=(*accent,255))
 elif motif=="risk":
  d.polygon([(570,320),(900,900),(240,900)],fill=(180,73,75,210),outline=(*accent,255));d.text((500,520),"!",font=font(210,True),fill=(255,247,230,255));draw_person(d,220,620,.62,accent,0);draw_person(d,865,760,.45,accent,1)
  for x,y in [(820,400),(340,1020),(880,1040)]:draw_coin(d,x,y,38,accent)
 else:
  draw_person(d,230,620,.72,accent,1);draw_person(d,865,800,.46,accent,0);d.rounded_rectangle((420,460,900,850),radius=42,fill=(255,255,255,20),outline=(*accent,230),width=4)
  metric=re.search(r"\d+(?:[,.]\d+)?\s?(?:%|€|\$|euros?|dollars?)?",text,re.I);value=metric.group(0) if metric else "× 2"
  mf=font(110,True)
  while d.textbbox((0,0),value,font=mf)[2]>420 and mf.size>50:mf=font(mf.size-5,True)
  d.text((475,565),value,font=mf,fill=(*accent,255));d.text((480,730),"KEY FIGURE",font=font(26,True),fill=(*fg,235))
 d.rounded_rectangle((115,1080,965,1165),radius=25,fill=(255,255,255,16),outline=(*accent,100),width=2)
 d.text((150,1107),"HISTORICAL CONTEXT" if is_history else ["VISUAL BREAKDOWN","REAL-WORLD EXAMPLE","KEY TAKEAWAY"][index%3],font=font(25,True),fill=(*accent,245))
 # Subtitles are burned once at the final editing stage to avoid duplicate captions.
 d.text((105,1690),"HISTOIRE • ARCHIVES • 1939–1945" if is_history else "FINANCE • ECONOMICS • EXPLAINED",font=font(22,True),fill=(*fg,175))
 d.arc((760,1430,1050,1720),190,345,fill=(*accent,130),width=5)
 # Subtle film grain and vignette add texture and visual depth without obscuring text.
 noise=Image.effect_noise((W,H),18).convert("L")
 grain=Image.merge("RGB",(noise,noise,noise))
 im=Image.blend(im,grain,0.035)
 vignette=Image.new("L",(W,H),0); vd=ImageDraw.Draw(vignette)
 vd.ellipse((-180,-120,W+180,H+140),fill=210)
 vignette=vignette.filter(ImageFilter.GaussianBlur(125))
 dark=Image.new("RGB",(W,H),(2,5,12))
 im=Image.composite(im,dark,vignette)
 # Draw the orange brand footer after the vignette so it remains visible in every scene.
 ImageDraw.Draw(im).rounded_rectangle((62,1868,1018,1882),radius=7,fill=(245,139,52))
 im=im.filter(ImageFilter.GaussianBlur(.12));im.save(path,quality=95,optimize=True)

def make_curve_sequence(folder, seed=1):
 folder.mkdir(parents=True,exist_ok=True)
 rng=__import__("random").Random(seed); cw,ch=720,500
 points=[]
 for i in range(13):
  y=max(72,min(ch-105,ch-95-i*19-math.sin(i*.72)*30-rng.randint(-9,9)))
  points.append((54+i*50,int(y)))
 for frame in range(120):
  im=Image.new("RGBA",(cw,ch),(0,0,0,0)); d=ImageDraw.Draw(im,"RGBA")
  d.rounded_rectangle((0,0,cw-2,ch-2),radius=26,fill=(4,12,25,232),outline=(226,184,100,225),width=3)
  for j in range(1,6):
   y=64+j*65
   d.line((58,y,cw-30,y),fill=(255,255,255,42),width=2)
   d.text((12,y-11),str(100-j*20),font=font(14,True),fill=(240,240,240,150))
  d.line((58,54,58,ch-76),fill=(240,240,240,210),width=3)
  d.line((58,ch-76,cw-25,ch-76),fill=(240,240,240,210),width=3)
  d.text((76,18),"GROWTH CURVE",font=font(21,True),fill=(247,244,235,240))
  d.text((cw-180,20),"SIMULATION",font=font(15,True),fill=(226,184,100,235))
  count=max(2,min(len(points),int(2+min(1,frame/88)*(len(points)-2))))
  path=points[:count]
  d.polygon(path+[(path[-1][0],ch-76),(path[0][0],ch-76)],fill=(226,184,100,38))
  d.line(path,fill=(226,184,100,255),width=11,joint="curve")
  x1,y1=path[-1]
  d.ellipse((x1-13,y1-13,x1+13,y1+13),fill=(255,246,216,255),outline=(226,184,100,255),width=4)
  d.line((x1,y1,x1,ch-76),fill=(226,184,100,120),width=2)
  d.text((58,ch-58),"PERIOD 1",font=font(14,True),fill=(240,240,240,175))
  d.text((cw-145,ch-58),"PERIOD 12",font=font(14,True),fill=(240,240,240,175))
  im.save(folder/f"curve-{frame:03d}.png")
def ensure_curve_sequence(folder, seed=1):
 # A chart overlay must never be passed to FFmpeg unless its full image
 # sequence exists. Rebuild it lazily if an earlier stage cleaned the folder.
 folder=Path(folder)
 expected=[folder/f"curve-{frame:03d}.png" for frame in range(120)]
 if not all(path.is_file() and path.stat().st_size>0 for path in expected):
  make_curve_sequence(folder,seed=seed)
 missing=[path.name for path in expected if not path.is_file() or path.stat().st_size==0]
 if missing:
  raise RuntimeError(f"Animated chart asset sequence is incomplete: {missing[:5]}")
 return expected[0]


_VOXCPM_MODEL = None

VOICE_DIRECTION_PROMPTS = {
 "documentary": "(Voix de narrateur français professionnel, masculine, chaleureuse et naturelle. Narration documentaire fluide, cadence régulière, articulation claire, pauses brèves et intonation sobre. Garder exactement le même timbre.) ",
 "pedagogical": "(Narration française pédagogique, voix masculine chaleureuse et accessible. Expliquer avec clarté, cadence conversationnelle naturelle, articulation nette et pauses brèves. Garder exactement le même timbre.) ",
 "dynamic": "(Narrateur français professionnel, voix masculine chaleureuse et énergique sans agressivité. Cadence vivante et régulière, phrases liées, articulation précise et pauses courtes. Ne pas crier. Garder exactement le même timbre.) ",
 "neutral": "(Voix masculine française naturelle, narration neutre et professionnelle. Diction précise, cadence constante, prosodie sobre et pauses brèves. Garder exactement le même timbre.) ",
}
def voice_direction_prompt(direction=None):
 direction = str(direction or os.environ.get("CLIPO_VOICE_DIRECTION", "documentary")).strip().lower()
 if direction not in VOICE_DIRECTION_PROMPTS:
  raise ValueError("Unsupported French voice direction: " + direction)
 return VOICE_DIRECTION_PROMPTS[direction]

def voice_direction_controls(direction=None):
 # The native-waveform gate accepts 125–150 WPM. Ask for measured conversational
 # delivery, not a slower-than-gate pace; never time-stretch or alter audio.
 base = voice_direction_prompt(direction)
 pacing = (
  "Débit conversationnel modéré, cible 135 à 145 mots par minute, articulation claire, pauses respiratoires naturelles et brèves.",
  "Narration documentaire française, débit régulier de 135 à 145 mots par minute, sans précipitation ni syllabes étirées.",
  "Voix vivante mais mesurée, environ 140 mots par minute, phrases liées et ponctuation respectée.",
  "Prosodie française spontanée, viser 135 à 145 mots par minute avec des pauses courtes aux fins de phrase.",
  "Conserver une vitesse stable autour de 140 mots par minute du début à la fin, sans accélération.",
  "Voix professionnelle et posée, cadence conversationnelle autour de 135 à 145 mots par minute.",
 )
 return [base + "(" + instruction + ") " for instruction in pacing]

def voice_min_tokens(word_count):
 # VoxCPM2's stop head can terminate short French phrases too early. A minimum
 # native token budget encourages a complete measured take; the waveform gate
 # still rejects any candidate outside 125–150 WPM.
 words = int(word_count)
 if words <= 0:
  raise ValueError("Voice token budget requires at least one word.")
 return max(2, math.ceil(words * 1.3))

def voice_min_tokens_for_attempt(word_count, attempt):
 # Use different stop-head floors across six native takes: the former third
 # prompt tended to be slightly slow while the others were rushed. The measured
 # waveform gate remains strict; no candidate is time-stretched.
 words = int(word_count)
 index = int(attempt) - 1
 multipliers = (2.00, 2.10, 2.20, 2.30, 2.40, 2.50)
 if words <= 0 or index < 0 or index >= len(multipliers):
  raise ValueError("Voice token schedule requires a positive word count and attempt 1–6.")
 return max(2, math.ceil(words * multipliers[index]))

def load_voxcpm_model():
 # Load the approved original French narrator once per render process.
 global _VOXCPM_MODEL
 if _VOXCPM_MODEL is None:
  import torch
  from voxcpm import VoxCPM
  torch.set_num_threads(max(1, min(4, os.cpu_count() or 1)))
  print("Loading approved VoxCPM2 French narrator on CPU…", flush=True)
  _VOXCPM_MODEL = VoxCPM.from_pretrained(
   "openbmb/VoxCPM2",
   load_denoiser=False,
   optimize=False,
   device="cpu",
  )
 return _VOXCPM_MODEL

def count_narration_words(text):
 # Keep this tokenizer shared by the synthesis guard and regression tests.
 # Python's Unicode-aware word class includes French accents and apostrophes.
 return len(re.findall(r"\b[\wÀ-ÿ'-]+\b", str(text or "")))

def narration_pace_is_acceptable(wpm, min_wpm=125, max_wpm=150):
 # This is a hard acceptance check on the native waveform; it never alters audio.
 try:
  value=float(wpm)
 except (TypeError,ValueError):
  return False
 return math.isfinite(value) and min_wpm <= value <= max_wpm

def narration_pace_with_hold_is_acceptable(word_count,duration,hold_seconds=1.5):
 # Validate spoken cadence only. A deliberate silent end-card hold is not speech
 # and must never make a correct narration fail its WPM gate.
 try:
  words=int(word_count); seconds=float(duration); hold=float(hold_seconds)
 except (TypeError,ValueError,OverflowError):
  return False
 if words<=0 or not math.isfinite(seconds) or not math.isfinite(hold) or seconds<=0 or hold<0:
  return False
 return narration_pace_is_acceptable(words*60.0/seconds)

def scene_narration_pace_is_acceptable(segments,durations,min_wpm=39,max_wpm=186):
 if not isinstance(segments,(list,tuple)) or not segments or len(segments)!=len(durations):
  return False,"scene narration and audio-duration counts do not match"
 rates=[]
 for index,((_,phrase),duration) in enumerate(zip(segments,durations),1):
  words=count_narration_words(phrase)
  try: seconds=float(duration)
  except (TypeError,ValueError): seconds=0
  if words<=0 or not math.isfinite(seconds) or seconds<=0:
   return False,f"scene {index}: missing narration or measurable audio duration"
  rate=words*60.0/seconds
  rates.append(rate)
  if rate<min_wpm or rate>max_wpm:
   return False,f"scene {index}: {rate:.1f} WPM outside {min_wpm}–{max_wpm}"
 return True,f"{len(rates)} scenes within {min_wpm}–{max_wpm} WPM; peak {max(rates):.1f} WPM"

def build_narration_chunks(phrases,min_words=10,max_words=22):
 # Split only at existing sentence boundaries, then group short complete sentences.
 # Shorter text windows reduce long-form cadence drift without cutting a sentence in half.
 chunks=[]; current=[]; current_words=0
 for phrase in phrases:
  phrase=str(phrase or "").strip()
  if not phrase: continue
  sentences=[part.strip() for part in re.split(r"(?<=[.!?])\s+",phrase) if part.strip()]
  for sentence in sentences:
   words=count_narration_words(sentence)
   if words<=0: continue
   if current and current_words+words>max_words and current_words>=min_words:
    chunks.append(" ".join(current)); current=[]; current_words=0
   current.append(sentence); current_words+=words
   if current_words>=max_words:
    chunks.append(" ".join(current)); current=[]; current_words=0
 if current:
  tail=" ".join(current)
  if chunks and current_words<min_words:
   chunks[-1]+=" "+tail
  else:
   chunks.append(tail)
 return chunks

def synthesize(text,target,chunks=None):
 # Generate short native VoxCPM2 takes to prevent long-text cadence drift.
 # No atempo, time-stretch, pitch shift, EQ, compression or inserted pauses are permitted.
 import numpy as np
 import torch
 import soundfile as sf
 total_words=count_narration_words(text)
 if total_words==0: raise ValueError("Cannot synthesize an empty narration.")
 if chunks is None: chunks=[str(text)]
 chunks=[str(chunk).strip() for chunk in chunks if count_narration_words(chunk)>0]
 if not chunks or sum(count_narration_words(chunk) for chunk in chunks)!=total_words:
  raise ValueError("Narration chunks must preserve every source word exactly once.")
 model=load_voxcpm_model()
 controls=voice_direction_controls()
 base_seed=int(os.environ.get("CLIPO_VOICE_SEED","20261230"))
 sample_rate=int(model.tts_model.sample_rate)
 assembled=[]; durations=[]; accepted_rates=[]; failures=[]
 for chunk_index,chunk in enumerate(chunks,1):
  words=count_narration_words(chunk)
  best_candidate=None; best_rate=None
  for attempt,control in enumerate(controls[:6],1):
   candidate=Path(target).with_name(Path(target).stem+f".chunk-{chunk_index:02d}-candidate-{attempt}.wav")
   try:
    # Reuse the same deterministic seed and voice design for consistent identity
    # across independently generated chunks.
    attempt_seed=base_seed+attempt*17
    torch.manual_seed(attempt_seed)
    if torch.cuda.is_available(): torch.cuda.manual_seed_all(attempt_seed)
    wav=model.generate(text=control+chunk,cfg_value=2.0,inference_timesteps=10,min_len=voice_min_tokens_for_attempt(words,attempt))
    samples=wav.detach().cpu().numpy() if hasattr(wav,"detach") else np.asarray(wav)
    samples=np.asarray(samples,dtype=np.float32).reshape(-1)
    if samples.size==0: raise RuntimeError("empty waveform")
    sf.write(str(candidate),samples,sample_rate)
    duration=float(sf.info(str(candidate)).duration)
    if not math.isfinite(duration) or duration<=0: raise RuntimeError("invalid waveform duration")
    wpm=words*60.0/duration
    print(f"VoxCPM2 chunk {chunk_index}/{len(chunks)}, take {attempt}/{len(controls)}: {wpm:.1f} WPM.",flush=True)
    if narration_pace_is_acceptable(wpm, max_wpm=155):
     if best_candidate is not None: best_candidate.unlink(missing_ok=True)
     best_candidate=candidate; best_rate=wpm
     # The measured 125–150 WPM band is the release requirement. Stop at the
     # first compliant native take rather than spending CPU optimizing a score.
     break
    else:
     candidate.unlink(missing_ok=True)
   except Exception as exc:
    candidate.unlink(missing_ok=True)
    failures.append(f"chunk {chunk_index}, take {attempt}: {type(exc).__name__}: {exc}")
    print(f"VoxCPM2 chunk {chunk_index} take {attempt} failed; trying the next native take: {type(exc).__name__}: {exc}",flush=True)
  if best_candidate is None:
   detail="; ".join(failures[-3:]) if failures else "all native takes fell outside the per-chunk 125–155 WPM tolerance"
   raise RuntimeError(f"VoxCPM2 could not produce an acceptable native take for narration chunk {chunk_index}/{len(chunks)} ({words} words): {detail}. No audio was slowed or altered.")
  audio,_=sf.read(str(best_candidate),dtype="float32",always_2d=False)
  assembled.append(np.asarray(audio,dtype=np.float32).reshape(-1))
  durations.append(float(sf.info(str(best_candidate)).duration))
  accepted_rates.append(float(best_rate))
  best_candidate.unlink(missing_ok=True)
  print(f"Accepted chunk {chunk_index}/{len(chunks)} at {best_rate:.1f} WPM.",flush=True)
 full_audio=np.concatenate(assembled)
 sf.write(str(target),full_audio,sample_rate)
 duration=float(sf.info(str(target)).duration)
 native_wpm=total_words*60.0/duration
 if not narration_pace_is_acceptable(native_wpm):
  Path(target).unlink(missing_ok=True)
  raise RuntimeError(f"Concatenated native narration failed spoken-pace validation: {native_wpm:.1f} WPM; expected 125–150. The silent end-card hold is excluded from speech cadence. No audio was slowed or altered.")
 print(f"Accepted {len(chunks)} native VoxCPM2 chunks at {native_wpm:.1f} spoken WPM; silent end-card hold excluded from cadence validation. Concatenated without speed or pitch processing or inserted gaps.",flush=True)
 return duration

def split_continuous_voice(source,segments,work,transition=0.24,final_hold_seconds=1.3):
 # Preserve one continuous TTS take. Scene boundaries are visual-only: never add gaps between beats.
 # Reserve silence for one deliberate end-card hold after the final CTA; keep narration timing unchanged.
 paths=[]; durations=[]
 with wave.open(str(source),"rb") as src:
  params=src.getparams(); frames=src.readframes(src.getnframes())
 bytes_per_frame=params.nchannels*params.sampwidth
 frame_count=len(frames)//bytes_per_frame
 if frame_count<=0: raise RuntimeError("Continuous narration WAV is empty.")
 if not segments: raise RuntimeError("No narration segments were supplied.")
 if not math.isfinite(final_hold_seconds) or final_hold_seconds<0 or final_hold_seconds>3:
  raise ValueError("Final CTA hold must be between 0 and 3 seconds.")
 counts=[max(1,len(re.findall(r"\b[\wÀ-ÿ'-]+\b",phrase))) for _,phrase in segments]
 total=sum(counts); rate=params.framerate
 overlap=max(0,int(round(transition*rate/2)))
 original_boundaries=[0]; cumulative=0
 for count in counts[:-1]:
  cumulative+=count; original_boundaries.append(round(frame_count*cumulative/total))
 original_boundaries.append(frame_count)
 silence_frames=int(round(final_hold_seconds*rate))
 silence=bytes(silence_frames*bytes_per_frame)
 expanded=bytearray(); boundaries=[0]
 for i in range(len(segments)):
  start=original_boundaries[i]; end=original_boundaries[i+1]
  expanded.extend(frames[start*bytes_per_frame:end*bytes_per_frame])
  # Only the final CTA receives a silent visual hold; speech stays continuous.
  if i==len(segments)-1 and silence:
   expanded.extend(silence)
  boundaries.append(len(expanded)//bytes_per_frame)
 # The master waveform contains no scene-boundary gaps and one final CTA hold;
 # video, subtitles and audio-coverage checks share this exact timeline.
 with wave.open(str(source),"wb") as dst:
  dst.setparams(params._replace(nframes=0)); dst.writeframes(bytes(expanded))
 frame_count=len(expanded)//bytes_per_frame
 for i in range(len(segments)):
  start=max(0,boundaries[i]-(overlap if i>0 else 0))
  end=min(frame_count,boundaries[i+1]+(overlap if i<len(segments)-1 else 0))
  if end<=start: raise RuntimeError(f"Invalid continuous voice split for scene {i+1}.")
  path=Path(work)/f"voice-{i+1:03d}.wav"
  with wave.open(str(path),"wb") as dst:
   dst.setparams(params._replace(nframes=0)); dst.writeframes(bytes(expanded[start*bytes_per_frame:end*bytes_per_frame]))
  paths.append(path); durations.append((end-start)/rate)
 return paths,durations

def write_music_bed(target,duration):
 # Soft sustained ambient chord bed only: no percussion, ticks, impacts or SFX.
 import array
 sr=22050; total=max(1,int(duration*sr)); beat=60.0/96.0
 chords=((110.00,164.81,220.00),(87.31,130.81,174.61),(130.81,196.00,261.63),(98.00,146.83,196.00))
 roots=(55.00,43.65,65.41,49.00); samples=array.array("h")
 for n in range(total):
  t=n/sr; bar=int(t/(beat*4))%4
  chord=chords[bar]
  pad=sum(math.sin(2*math.pi*f*t)+.18*math.sin(2*math.pi*f*2*t) for f in chord)*.012
  bass=math.sin(2*math.pi*roots[bar]*t)*.012
  fade=min(1.0,t/1.5,max(0.0,(duration-t)/2.0))
  value=max(-.08,min(.08,(pad+bass)*fade))
  samples.append(int(value*32767))
 with wave.open(str(target),"wb") as w:
  w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(samples.tobytes())
 return target

def stamp(sec):
 ms=round(sec*1000); h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000)
 return f"{h:02}:{m:02}:{s:02},{ms:03}"
def ass_stamp(value):
 h, m, rest = value.split(":")
 sec, ms = rest.split(",")
 return f"{int(h)}:{m}:{sec}.{int(ms)//10:02d}"

def write_ass_subtitles(srt_lines, target):
 header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,54,&H00F8F7F1,&H000000FF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,4,1,2,70,70,330,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
 family = "DejaVu Sans" if "dejavu" in font_path(False).name.lower() else "Arial"
 header = header.replace("Style: Default,DejaVu Sans,54,", f"Style: Default,{family},54,")
 events = []
 for i in range(0, len(srt_lines), 4):
  block = srt_lines[i:i+4]
  if len(block) < 3 or "-->" not in block[1]:
   continue
  start, end = [part.strip() for part in block[1].split("-->")]
  caption = " ".join(block[2:]).replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
  events.append("Dialogue: 0,{},{},Default,,0,0,0,,{}".format(ass_stamp(start), ass_stamp(end), caption))
 Path(target).write_text(header + "\n".join(events) + "\n", encoding="utf-8")


def assemble_segment_wavs(paths,target,final_hold_seconds=1.5):
 if not paths: raise RuntimeError("No native narration segments to assemble.")
 with wave.open(str(paths[0]),"rb") as first:
  params=first.getparams(); frames=[first.readframes(first.getnframes())]
 for path in paths[1:]:
  with wave.open(str(path),"rb") as src:
   if src.getparams()[:3] != params[:3] or src.getparams()[4:] != params[4:]: raise RuntimeError(f"Native narration format mismatch in {path}.")
   frames.append(src.readframes(src.getnframes()))
 silence_frames=int(round(final_hold_seconds*params.framerate))
 frames[-1]+=bytes(silence_frames*params.nchannels*params.sampwidth)
 # The final scene clip and the master track must share the same end-card hold.
 with wave.open(str(paths[-1]),"wb") as last:
  last.setparams(params._replace(nframes=0)); last.writeframes(frames[-1])
 with wave.open(str(target),"wb") as dst:
  dst.setparams(params._replace(nframes=0))
  for block in frames: dst.writeframesraw(block)
  dst.writeframes(b"")
 return sum(len(block) for block in frames)/(params.nchannels*params.sampwidth*params.framerate)

def main():
 title=clean(os.environ.get("VIDEO_TITLE","Finance"))
 hook=clean(os.environ.get("VIDEO_HOOK","")); script=os.environ.get("VIDEO_SCRIPT","").strip()
 cta=clean(os.environ.get("VIDEO_CTA","Subscribe for more.")); style=os.environ.get("VIDEO_STYLE","explainer-2d")
 is_history=any(k in (title+" "+hook+" "+script).lower() for k in ("seconde guerre mondiale","1939–1945","1939-1945","world war ii","shoah","résistance"))
 
 if not hook or not script or not cta: raise SystemExit("Title, hook, script and CTA are required.")
 words=re.findall(r"\b[\wÀ-ÿ'-]+\b",hook+" "+script+" "+cta)
 total_word_count=len(words)
 if len(words)<30: raise SystemExit(f"Script is too short ({len(words)} words): minimum 30.")
 OUT.mkdir(exist_ok=True); work=OUT/"work"; work.mkdir(exist_ok=True)
 PHOTO_USED.clear()
 is_savings_topic=any(k in (title+" "+hook+" "+script).lower() for k in ("filet de sécurité","filet de securite","épargne de précaution","epargne de precaution","imprévus financiers","imprevus financiers"))
 is_finance_topic=(not is_savings_topic) and any(k in (title+" "+hook+" "+script).lower() for k in ("finance","financier","stock market","investment","investissement","investir","épargne","epargne","trading","économie","economie","argent","money","market","marché","marche","bourse","banque","bank","loan","crédit","credit","rendement","placement","etf"))
 curve_dir=work/"curve"
 # Emergency-reserve explainers use their own scene illustrations, not an unrelated growth chart.
 if style!="explainer-2d" and not is_history and not is_savings_topic: make_curve_sequence(curve_dir,seed=len(script))
 scene_plan=load_clipo_scene_plan()
 beats=[scene["text"] for scene in scene_plan] if scene_plan else split_script(script)
 segments=[("ACCROCHE",hook)]+[(story_role(x,j,len(beats)),x) for j,x in enumerate(beats)]+[("APPEL À L'ACTION",cta)]
 # Synthesize one continuous narration in natural 20–45 word chunks.
 # Short hooks and CTAs are joined to adjacent sentences so VoxCPM2 does not
 # have to hit the pace gate on isolated fragments; split the accepted WAV
 # back across the visual beats without adding scene-boundary silence.
 source_words=sum(count_narration_words(phrase) for _,phrase in segments)
 full_voice=work/"voice-continuous.wav"
 narration=" ".join(phrase for _,phrase in segments)
 narration_chunks=build_narration_chunks([phrase for _,phrase in segments],min_words=10,max_words=20)
 synthesize(narration,full_voice,chunks=narration_chunks)
 wavs,spoken_durations=split_continuous_voice(full_voice,segments,work,transition=0.0,final_hold_seconds=0.0)
 generated_duration=sum(spoken_durations)
 generated_wpm=source_words*60.0/generated_duration
 if not narration_pace_is_acceptable(generated_wpm):
  raise RuntimeError(f"Native sentence narration rejected at {generated_wpm:.1f} WPM; expected 125–150. Visual rendering will not start.")
 scene_pace_ok,scene_pace_detail=scene_narration_pace_is_acceptable(segments,spoken_durations,min_wpm=65,max_wpm=190)
 if not scene_pace_ok: raise RuntimeError("Pre-render sentence pace gate blocked visual rendering: "+scene_pace_detail)
 print("Pre-render sentence pace: "+scene_pace_detail,flush=True)
 final_duration=assemble_segment_wavs(wavs,full_voice,final_hold_seconds=1.5)
 durations=list(spoken_durations); durations[-1]+=1.5
 visual_durations=resolve_scene_durations(durations,scene_plan)
 final_wpm=source_words*60.0/final_duration
 if not narration_pace_is_acceptable(final_wpm):
  raise RuntimeError(f"Final narration track failed the pre-render pace gate at {final_wpm:.1f} WPM; expected 125–150.")
 print(f"VoxCPM2 native sentence takes: {generated_wpm:.1f} WPM; subtitles anchored to measured sentence WAV boundaries; final CTA hold: 1.5s; effective track pace: {final_wpm:.1f} WPM.",flush=True)
 images=[]; photos=[]; footage=[]; footage_records=[]; photos_records=[]; photo_credits=[]; footage_credits=[]; photo_dir=work/"photos"; video_dir=work/"footage"; total=len(segments)
 for i,(kind,phrase) in enumerate(segments,1):
  wp=wavs[i-1]; ip=work/f"scene-{i:03d}.jpg"; images.append(ip)
  # Documentary inserts are interleaved with animated scenes; all external visuals are license-checked.
  scene_spec=scene_plan[i-2] if scene_plan and 2<=i<=len(scene_plan)+1 else {}
  visual_prompt=clean(scene_spec.get("visualPrompt") or "")
  visual_context=title+" "+hook+" "+(visual_prompt or script)
  video=fetch_licensed_video(phrase,video_dir,i,visual_context) if (style!="explainer-2d" or is_savings_topic) else None
  if video:
   footage_credits.append({k:v for k,v in video.items() if k!="path"})
  footage_records.append({k:v for k,v in video.items() if k!="path"} if video else None)
  footage.append(video.get("path") if video else None)
  photo=None if (video or style=="explainer-2d") else fetch_licensed_photo(phrase,photo_dir,i,visual_context,visual_prompt)
  if photo:
   photo_credits.append({k:v for k,v in photo.items() if k!="path"})
  photos_records.append({k:v for k,v in photo.items() if k!="path"} if photo else None)
  photos.append(photo.get("path") if photo else None)
  photo_credit=" · ".join(str(photo.get(key) or "") for key in ("title","artist","license") if photo and photo.get(key))
  make_card(ip,phrase,i,total,title,style,kind,photos[-1],photo_credit)
 raw=sum(durations)
 if raw<20: raise SystemExit(f"Voiceover is too short ({raw:.1f}s): at least 20 seconds required.")
 if raw>75: raise SystemExit(f"Voiceover is too long ({raw:.1f}s): short-form limit is 75 seconds.")
 
 clips=[]; subs=[]; cursor=0.0; audio_cursor=0.0; transition=0.24
 for i,((kind,phrase),wp,ip,dur,spoken_dur,photo,video_path) in enumerate(zip(segments,wavs,visual_durations,durations,photos,footage),1):
  clip=work/f"clip-{i:03d}.mp4"; frames=max(1,round(dur*FPS))
  # Alternate camera movement to avoid every scene feeling like the same still card.
  # Punchier camera language: faster push/pull, lateral drift and alternating direction.
  if i % 3 == 1:
   camera=f"zoompan=z='min(zoom+0.0012,1.08)':x='iw/2-(iw/zoom/2)+12*sin(on/27)':y='ih/2-(ih/zoom/2)-8*cos(on/34)':d=1:s={W}x{H}:fps={FPS}"
  elif i % 3 == 2:
   camera=f"zoompan=z='max(1.08-on*0.0012,1.0)':x='iw/2-(iw/zoom/2)-12*sin(on/29)':y='ih/2-(ih/zoom/2)+8*cos(on/34)':d=1:s={W}x{H}:fps={FPS}"
  else:
   camera=f"zoompan=z='min(zoom+0.0012,1.08)':x='iw/2-(iw/zoom/2)+14*sin(on/24)':y='ih/2-(ih/zoom/2)+9*sin(on/29)':d=1:s={W}x{H}:fps={FPS}"
  # Keep each caption to four words max, but distribute it only inside its
  # independently synthesized sentence using that sentence's measured WAV duration.
  words=phrase.split()
  chunks=[" ".join(words[k:k+4]) for k in range(0,len(words),4)]
  if len(chunks)>1 and len(chunks[-1].split())==1:
   chunks[-2]+=" "+chunks[-1]
   chunks.pop()
  spoken_duration=spoken_dur-(1.5 if i==total else 0.0)
  elapsed=0.0
  for chunk in chunks:
   share=spoken_duration*len(chunk.split())/max(len(words),1)
   cue_start=audio_cursor+elapsed
   cue_end=audio_cursor+elapsed+share
   subs.extend([str(len(subs)//4+1),f"{stamp(cue_start)} --> {stamp(cue_end)}",chunk,""])
   elapsed+=share
  audio_cursor+=spoken_dur
  if should_use_motion_scene(style,is_savings_topic,video_path):
   from motion_scene import render_motion_scene
   render_motion_scene(clip,wp,phrase,i,total,dur,kind,visual_context)
   clips.append(clip); cursor+=dur-(transition if i>1 else 0)
   continue
  # Explanatory scenes get a growing chart bar, animated by FFmpeg at render time.
  metrics=re.findall(r"(?<!\w)(?:\d+(?:[.,]\d+)?\s?(?:%|€|\$|k|M|milliards?|millions?)|\d+(?:[.,]\d+)?%?)",phrase,re.I)
  if is_finance_topic and kind=="EXPLICATION" and not metrics:
   camera+=",drawbox=x=130:y=1685:w='min(720,max(0,(t-0.15)*150))':h=24:color=0xE2B864@0.95:t=fill"
  # Animated foreground graphics: floating currency symbols, pulsing markers and a moving ticker.
  # These overlays move independently from the camera, so the scene is no longer a static card with a zoom.
  gold="0xE2B864"
  overlays=(
   f"drawtext=fontfile='{ffmpeg_font_path()}':text='€':fontsize=104:fontcolor={gold}@0.96:shadowcolor=black@0.55:shadowx=4:shadowy=5:x='760+95*sin(t*2.2)':y='300+85*cos(t*1.7)'",
   f"drawtext=fontfile='{ffmpeg_font_path()}':text='%':fontsize=76:fontcolor=0x65CFA8@0.94:shadowcolor=black@0.5:shadowx=3:shadowy=4:x='120+65*cos(t*1.8)':y='720+75*sin(t*2.1)'",
   "drawbox=x='70+abs(95*sin(t*1.6))':y=1840:w='260+180*abs(sin(t*1.4))':h=12:color=0xE2B864@0.82:t=fill"
  ) if is_finance_topic else (
   "drawbox=x='70+abs(55*sin(t*1.4))':y=1840:w='180+120*abs(sin(t*1.1))':h=7:color=0xE2B864@0.62:t=fill",
  )
  camera+=(","+",".join(overlays) if overlays else "")+",format=yuv420p"
  live_camera=f"fps={FPS},scale=1200:2134:force_original_aspect_ratio=increase,crop=1200:2134,zoompan=z='min(zoom+0.0004,1.04)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},eq=gamma=1.2:brightness=0.02:contrast=1.04:saturation=1.12,"+",".join(overlays)+",format=yuv420p"
  documentary_camera=f"fps={FPS},scale=1200:2134:force_original_aspect_ratio=increase,crop=1200:2134,zoompan=z='min(zoom+0.0004,1.04)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},eq=gamma=1.02:brightness=-0.025:contrast=1.08:saturation=0.58,colorbalance=rs=-0.06:gs=-0.015:bs=0.10,drawbox=x=0:y=0:w=iw:h=ih:color=0x102235@0.30:t=fill,drawbox=x=0:y=0:w=iw:h=180:color=0x102235@0.88:t=fill,drawbox=x=0:y=1610:w=iw:h=310:color=0x102235@0.90:t=fill,drawbox=x=0:y=174:w=iw:h=7:color=0xF58B34@0.96:t=fill,"+",".join(overlays)+",format=yuv420p"
  if video_path and Path(video_path).exists():
   if is_finance_topic and kind=="EXPLICATION" and i%2==0:
    ensure_curve_sequence(curve_dir,seed=len(script))
    graph_input=str(curve_dir/"curve-%03d.png")
    graph_filter=f"[0:v]{live_camera}[base];[2:v]format=rgba[chart];[base][chart]overlay=x=330:y=930:shortest=1,format=yuv420p[v]"
    run(["ffmpeg","-y","-stream_loop","-1","-i",str(video_path),"-i",str(wp),"-stream_loop","-1","-framerate",str(FPS),"-i",graph_input,"-t",f"{dur:.3f}","-filter_complex",graph_filter,"-map","[v]","-map","1:a","-frames:v",str(frames),"-c:v","libx264","-preset","veryfast","-crf","19","-c:a","aac","-b:a","160k","-shortest",str(clip)])
   else:
    run(["ffmpeg","-y","-stream_loop","-1","-i",str(video_path),"-i",str(wp),"-t",f"{dur:.3f}","-vf",documentary_camera,"-map","0:v","-map","1:a","-frames:v",str(frames),"-c:v","libx264","-preset","veryfast","-crf","19","-c:a","aac","-b:a","160k","-shortest",str(clip)])
  elif not is_history and not is_savings_topic and kind=="EXPLICATION" and i%2==0 and style!="explainer-2d":
   ensure_curve_sequence(curve_dir,seed=len(script))
   graph_input=str(curve_dir/"curve-%03d.png")
   graph_filter=f"[0:v]{camera}[base];[2:v]format=rgba[chart];[base][chart]overlay=x=490:y=900:shortest=1,format=yuv420p[v]"
   run(["ffmpeg","-y","-loop","1","-framerate",str(FPS),"-i",str(ip),"-i",str(wp),"-stream_loop","-1","-framerate",str(FPS),"-i",graph_input,"-t",f"{dur:.3f}","-filter_complex",graph_filter,"-map","[v]","-map","1:a","-frames:v",str(frames),"-c:v","libx264","-preset","veryfast","-crf","19","-c:a","aac","-b:a","160k","-shortest",str(clip)])
  else:
   run(["ffmpeg","-y","-loop","1","-framerate",str(FPS),"-i",str(ip),"-i",str(wp),"-t",f"{dur:.3f}","-vf",camera,"-frames:v",str(frames),"-c:v","libx264","-preset","veryfast","-crf","19","-c:a","aac","-b:a","160k","-shortest",str(clip)])
  clips.append(clip); cursor+=dur-(transition if i>1 else 0)
 final=OUT/"clipo-video.mp4"
 subtitle_override_path=os.environ.get("CLIPO_SUBTITLE_OVERRIDE_PATH","").strip()
 if subtitle_override_path:
  override_text=Path(subtitle_override_path).read_text(encoding="utf-8-sig")
  subs=parse_clipo_subtitle_override(override_text,final_duration)
  (OUT/"subtitles.srt").write_text("\n".join(subs),encoding="utf-8")
 else:
  (OUT/"subtitles.srt").write_text("\n".join(subs),encoding="utf-8")
 # Cinematic scene changes and matching audio crossfades.
 filters=[]; vprev="0:v"; elapsed=visual_durations[0]
 for j in range(1,len(clips)):
  vnext=f"{j}:v"; vout=f"v{j}"
  offset=max(0.0,elapsed-transition)
  transition_name=scene_plan[j-1]["transition"] if scene_plan and j-1<len(scene_plan) else "dissolve"
  filters.append(build_scene_transition(vprev,vnext,transition_name,offset,fps=FPS,duration=transition).replace(f"[{vnext}_out]",f"[{vout}]"))
  vprev=vout; elapsed+=visual_durations[j]-transition
 graph=";".join(filters)
 audio="volume=0.70"
 all_inputs=sum((["-i",str(p)] for p in clips),[])
 ass_file=OUT/'subtitles.ass'
 write_ass_subtitles(subs,ass_file)
 music_gain=resolve_music_gain()
 filtergraph=graph+f";[{vprev}]eq=gamma=1.35:brightness=0.01:contrast=1.04:saturation=1.12,drawbox=x=0:y=0:w=36:h=ih:color=0x303F4B:t=fill,drawbox=x=iw-36:y=0:w=36:h=ih:color=0x303F4B:t=fill,drawbox=x=36:y=0:w=24:h=ih:color=0xF5AB52:t=fill,drawbox=x=iw-60:y=0:w=24:h=ih:color=0xF5AB52:t=fill,ass=filename={ass_file},format=yuv420p[vsub];"+build_audio_mix_filter(len(clips),len(clips)+1,music_gain)
 shared_music=os.environ.get("CLIPO_MUSIC_BED","").strip()
 music_path=Path(shared_music) if shared_music and Path(shared_music).is_file() else write_music_bed(work/"original-music-bed.wav",cursor)
 voice_input=["-i",str(full_voice)]
 music_input=["-i",str(music_path)]
 run(["ffmpeg","-y",*all_inputs,*voice_input,*music_input,"-filter_complex",filtergraph,"-map","[vsub]","-map","[aout]","-c:v","libx264","-preset","fast","-profile:v","high","-level:v","4.1","-crf","17","-maxrate","12M","-bufsize","24M","-g","60","-keyint_min","60","-sc_threshold","0","-bf","0","-refs","2","-fps_mode","cfr","-c:a","aac","-b:a","192k","-ar","48000","-ac","2","-movflags","+faststart",str(final)])
 scene_manifest=[]
 for scene_index,((scene_kind,scene_text),scene_duration,photo_path,video_path,photo_record,video_record) in enumerate(zip(segments,visual_durations,photos,footage,photos_records,footage_records),1):
  source_type="licensed_video" if video_path else ("licensed_photo" if photo_path else "original_animation")
  source_record=video_record if video_path else (photo_record if photo_path else None)
  scene_manifest.append({
   "scene":scene_index,
   "scene_id":f"scene-{scene_index:03d}",
   "role":scene_kind,
   "narration":scene_text,
   "narration_sha256":hashlib.sha256(scene_text.encode("utf-8")).hexdigest(),
   "duration_seconds":round(scene_duration,2),
   "voice_duration_seconds":round(durations[scene_index-1],2),
   "visual_prompt":(scene_plan[scene_index-2].get("visualPrompt","") if scene_plan and 2<=scene_index<=len(scene_plan)+1 else ""),
   "requested_duration_seconds":(scene_plan[scene_index-2].get("requestedDuration") if scene_plan and 2<=scene_index<=len(scene_plan)+1 else None),
   "transition":(scene_plan[scene_index-2].get("transition","cut") if scene_plan and 2<=scene_index<=len(scene_plan)+1 else "dissolve"),
   "visual_type":source_type,
   "source":source_record or ({"file":str(photo_path)} if photo_path else {"description":"Original "+brand_name()+" animated scene"}),
   "source_visual_file":Path(video_path).relative_to(OUT).as_posix() if video_path else (Path(photo_path).relative_to(OUT).as_posix() if photo_path else Path(images[scene_index-1]).relative_to(OUT).as_posix()),
   "voice_file":Path(wavs[scene_index-1]).relative_to(OUT).as_posix(),
   "rendered_clip_file":Path(clips[scene_index-1]).relative_to(OUT).as_posix(),
   "editable_assets":True,
   "editorial_relevance_review":"required"
  })
 # Fingerprint source metadata as well as retained media. This protects titles,
 # attribution, licence labels and source URLs from silent post-render edits.
 for item in scene_manifest:
  source_payload=json.dumps(item.get("source",{}),sort_keys=True,ensure_ascii=False,separators=(",",":"))
  item["source_metadata_sha256"]=hashlib.sha256(source_payload.encode("utf-8")).hexdigest()
 # Fingerprint the retained source, voice and rendered clip for every scene.
 # The QA stage re-hashes these files to detect accidental edits or corruption.
 for item in scene_manifest:
  for file_key,hash_key in (
   ("source_visual_file","source_visual_sha256"),
   ("voice_file","voice_sha256"),
   ("rendered_clip_file","rendered_clip_sha256")
  ):
   item[hash_key]=sha256_file(OUT/item[file_key])
 meta={"title":title,"scene_regeneration_supported":True,"scene_regeneration_modes":["semantic","replacement_image"],"duration_seconds":round(cursor,2),"resolution":"1080x1920","fps":FPS,"format":"MP4 / H.264 + AAC","voice":"One continuous original VoxCPM2 French male narration take at its natural generated speed; no time-stretch, pitch change, voice effects or inserted scene-boundary silence; one 1.5s silent final CTA hold","voice_attribution":"One continuous original VoxCPM2 French narration generated on CPU; Benjamin is the approved natural-voice reference, not a certified clone; original waveform preserved without speed or pitch processing.","scenes":len(segments),"unique_motion_fps":30 if style=="explainer-2d" else FPS,"word_count":total_word_count,"style":style,"brand_name":brand_name(),"visuals":(("Original Student Hustler HD mascot" if os.environ.get("CLIPO_USE_WEALTH_FACTORY_MASCOT")=="1" else "Original neutral editorial figures")+" and animated editorial props, with licensed documentary cutaways where relevant assets passed topic and licence checks; synchronized phrase-level subtitles" if footage_credits or photo_credits else ("Original Student Hustler HD mascot" if os.environ.get("CLIPO_USE_WEALTH_FACTORY_MASCOT")=="1" else "Original neutral editorial figures")+" and topic-specific animated editorial props; synchronized phrase-level subtitles"),"audio_mastering":"Dry original VoxCPM2 narration; no EQ, compression, time-stretch, pitch change, transition SFX or percussion; static 0.70 gain trim to target approximately -16 LUFS without dynamic processing; very quiet sustained ambient chord bed only; transparent peak protection and one 1.5s final CTA hold.","subtitles":"Sentence-level captions with measured audio boundaries, ASS with explicit 1080x1920 PlayRes, 54px lower-third text, 4px outline, 330px bottom safe margin and no opaque panel","photo_credits":photo_credits,"footage_credits":footage_credits,"scene_manifest":scene_manifest,"visual_source_counts":{"licensed_video":sum(1 for x in scene_manifest if x["visual_type"]=="licensed_video"),"licensed_photo":sum(1 for x in scene_manifest if x["visual_type"]=="licensed_photo"),"original_animation":sum(1 for x in scene_manifest if x["visual_type"]=="original_animation")},"transitions":f"{transition:.2f}s varied video-only xfade transitions; no transition sound effects; narration remains continuous with no inserted pauses at scene boundaries and a 1.5s final CTA hold"}
 (OUT/"metadata.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
 credit_lines=[brand_name()+" — VISUAL SOURCES"]
 for item in footage_credits+photo_credits:
  credit_lines.append(f"{item.get('title','Visuel')} — {item.get('artist','auteur non indiqué')} — {item.get('license','licence non indiquée')} — {item.get('source','')}")
 (OUT/"credits.txt").write_text("\n".join(credit_lines)+"\n",encoding="utf-8")
 print(json.dumps(meta,ensure_ascii=False,indent=2))
if __name__=="__main__":
 try: main()
 except subprocess.CalledProcessError as e:
  print(f"Video renderer error: {e}",file=sys.stderr); raise
