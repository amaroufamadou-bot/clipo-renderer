# Wealth Factory cloud renderer: preserve the approved VoxCPM2 voice and phone-first frame geometry.
# Cadence regression fix for resolutions-financieres-2027: vary native voice directions across retries.
# Trigger a fresh verified production after fixing GitHub issue permissions.
#!/usr/bin/env python3
"""Wealth Factory French narration renderer using the approved VoxCPM2 voice."""
from __future__ import annotations
import json, os, re, subprocess, sys, wave, math, hashlib, time, urllib.request, urllib.error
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
 # Use only the approved Student Hustler HD pose; never draw a procedural substitute.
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
def fetch_licensed_photo(phrase,folder,index,context=""):
 import urllib.request, urllib.parse, html
 folder.mkdir(parents=True,exist_ok=True)
 t=phrase.lower()
 context_text=(context or "").lower()
 if any(k in context_text for k in ("filet de sécurité","filet de securite","épargne de précaution","epargne de precaution","imprévus financiers","imprevus financiers")): return None
 is_wwii=any(k in context_text for k in ["seconde guerre mondiale","1939–1945","1939-1945","world war ii"])
 if any(k in t for k in ["abonnement","abonnements","prélèvement","prelevement","mensuel","mensualité","mensualite","subscription","recurring payment","streaming"]):
  query="subscription service smartphone recurring payment credit card streaming"; relevant=("subscription","streaming","payment","credit card","smartphone","mobile","billing","invoice","online service","monthly")
 if any(k in t for k in ["inflation","prix","panier","courses","supermarché","achat","consomm"]):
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
  return None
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
    if matches < 1: continue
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
 # Source colors compensate for the final gamma grade so the rendered MP4,
 # not merely the source still, matches the approved deep-navy benchmark.
 navy=(19,31,45); navy_light=(14,24,36); cream=(248,248,245)
 orange=(245,171,82); mint=(54,78,101); ink=(17,28,42)
 im=Image.new("RGB",(W,H),navy); d=ImageDraw.Draw(im,"RGBA")
 # Subtle architectural grid and layered panels give the vertical frame depth.
 for x in range(0,W,120):
  d.line((x,0,x,H),fill=(255,255,255,9),width=1)
 for y in range(0,H,120):
  d.line((0,y,W,y),fill=(255,255,255,8),width=1)
 d.ellipse((650,-260,1320,420),fill=(*orange,22))
 d.ellipse((-330,1050,390,1770),fill=(*mint,18))
 d.text((62,54),"WEALTH FACTORY",font=font(25,True),fill=cream)
 d.text((760,60),f"{index:02d} / {total:02d}",font=font(22,True),fill=orange)
 # The exact episode title is always displayed at the top, never the source title.
 title_font=font(48,True); title_lines=fit_lines(d,title.upper(),title_font,930)
 if len(title_lines)>2:
  title_font=font(42,True); title_lines=fit_lines(d,title.upper(),title_font,930)
 for title_line,title_y in zip(title_lines[:2],(145,205)):
  d.text((62,title_y),title_line,font=title_font,fill=orange,stroke_width=0)
 d.rounded_rectangle((62,112,1018,124),radius=6,fill=(255,255,255,35))
 d.rounded_rectangle((62,112,62+int(956*index/max(total,1)),124),radius=6,fill=orange)
 # Large headline with a restrained orange emphasis on numeric claims.
 f=font(64,True); lines=[]; line=""
 for word in text.upper().split():
  candidate=(line+" "+word).strip()
  if d.textbbox((0,0),candidate,font=f)[2] <= 940: line=candidate
  else:
   if line: lines.append(line)
   line=word
 if line: lines.append(line)
 y=286
 for s in lines[:3]:
  d.text((62,y),s,font=f,fill=cream,stroke_width=0)
  y+=76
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
 # The canonical Student Hustler HD pack is the only permitted mascot source.
 # Rotate only between the three approved poses; never draw a procedural substitute.
 draw_person(d,270,1310,1.05,orange,(index-1)%3)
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
 d.text((82,80),"ARCHIVES • 1939–1945" if is_history else "WEALTH FACTORY  /  EXPLAINED",font=font(22,True),fill=white)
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

def make_card(path,text,index,total,title,style,kind,photo_path=None):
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
 d.ellipse((82,83,108,109),fill=(*accent,255));d.text((128,78),"ARCHIVES • 1939–1945" if is_history else "WEALTH FACTORY",font=font(24,True),fill=(*fg,245))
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
MAX_NATIVE_TAKES = 4
MAX_MODEL_GENERATIONS_PER_NATIVE_TAKE = 1

def load_voxcpm_model():
 # Load the approved original French narrator once per render process.
 global _VOXCPM_MODEL
 if _VOXCPM_MODEL is None:
  import torch
  from voxcpm import VoxCPM
  cpu_threads=max(1, min(4, os.cpu_count() or 1))
  torch.set_num_threads(cpu_threads)
  try:
   torch.set_num_interop_threads(1)
  except RuntimeError:
   pass  # Another imported CPU backend may already have initialized inter-op workers.
  print(f"VoxCPM2 CPU thread configuration: intra-op={torch.get_num_threads()}, inter-op={torch.get_num_interop_threads()}, detected CPUs={os.cpu_count() or 1}.",flush=True)
  print("Loading approved VoxCPM2 French narrator on CPU…", flush=True)
  model_started=time.perf_counter()
  _VOXCPM_MODEL = VoxCPM.from_pretrained(
   "openbmb/VoxCPM2",
   load_denoiser=False,
   optimize=False,
   device="cpu",
  )
  print(f"VoxCPM2 model ready in {time.perf_counter()-model_started:.1f}s.",flush=True)
 return _VOXCPM_MODEL

def count_narration_words(text):
 # Keep this tokenizer shared by the synthesis guard and regression tests.
 # Python's Unicode-aware word class includes French accents and apostrophes.
 return len(re.findall(r"\b[\wÀ-ÿ'-]+\b", str(text or "")))

NATIVE_TARGET_WPM = 130.0
NATIVE_TOKENS_PER_WORD = 2.36
NATIVE_MAX_TOKEN_MULTIPLIER = 1.50
MAX_RAW_NARRATION_SECONDS = 80.0
FINAL_HOLD_SECONDS = 1.5

def final_video_duration_from_segments(durations,transition=0.24):
 values=[float(duration) for duration in durations]
 try: overlap=float(transition)
 except (TypeError,ValueError,OverflowError): raise ValueError("Scene transition must be numeric.")
 if any(not math.isfinite(value) or value<=0 for value in values) or not math.isfinite(overlap) or overlap<0:
  raise ValueError("Scene durations and transition must be finite and non-negative.")
 if not values: return 0.0
 return sum(values)-overlap*(len(values)-1)

def subtitle_timeline_durations(clip_durations, transition=0.24):
 # Each split voice clip carries half of each adjacent visual crossfade on
 # both sides. Those overlaps are useful for seamless clip audio, but they
 # must not be counted twice on the global subtitle timeline.
 values=[float(duration) for duration in clip_durations]
 try: overlap=float(transition)
 except (TypeError,ValueError,OverflowError): raise ValueError("Scene transition must be numeric.")
 if any(not math.isfinite(value) or value<=0 for value in values) or not math.isfinite(overlap) or overlap<0:
  raise ValueError("Scene durations and transition must be finite and non-negative.")
 half=overlap/2
 timeline=[value-(half if index>0 else 0)-(half if index<len(values)-1 else 0)
           for index,value in enumerate(values)]
 if any(value<=0 for value in timeline):
  raise ValueError("Scene duration is too short after removing crossfade overlap.")
 return timeline

def editorial_section_pause_count(segments):
 if not isinstance(segments,(list,tuple)) or not segments:
  raise ValueError("Editorial pause count requires narration segments.")
 return sum(1 for current,following in zip(segments,segments[1:]) if current[0] != following[0])

def minimum_native_wpm_for_duration(word_count,max_total_seconds=MAX_RAW_NARRATION_SECONDS,hold_seconds=FINAL_HOLD_SECONDS,section_pause_count=0,pause_seconds=1.5):
 words=int(word_count)
 try: total=float(max_total_seconds); hold=float(hold_seconds); pauses=int(section_pause_count); pause=float(pause_seconds)
 except (TypeError,ValueError,OverflowError): raise ValueError("Narration duration limits must be numeric.")
 available=total-hold-pauses*pause
 if words<=0 or not math.isfinite(total) or not math.isfinite(hold) or not math.isfinite(pause) or total<=0 or hold<0 or pauses<0 or pause<0 or available<=0:
  raise ValueError("Narration duration budget is invalid.")
 return max(100.0,words*60.0/available)

def native_min_tokens_for_pace(word_count):
 # Run 53024506139 measured 127.2 WPM at min_len=453 for 172 words.
 # The adaptive correction to target 142 WPM is 406 tokens; use that as the
 # first-take floor so the run avoids an expensive known-bad first take.
 # VoxCPM2 min_len is native audio tokens, not a time-stretch.
 words=int(word_count)
 if words<=0:
  raise ValueError("Native token budget requires at least one narration word.")
 return max(2,math.ceil(words*NATIVE_TOKENS_PER_WORD))

def native_max_tokens_for_pace(word_count):
 # Bound pathological stop-head runs. The previous implicit max_len could be
 # text_token_count * 6 (thousands of autoregressive steps), even for a <75s
 # narration. A 1.5x ceiling leaves room for the single cadence correction;
 # the waveform duration/WPM gates still decide whether the take is accepted.
 base = native_min_tokens_for_pace(word_count)
 return max(base + 1, math.ceil(base * NATIVE_MAX_TOKEN_MULTIPLIER))

def adaptive_native_min_tokens(base_min_len, measured_wpm, target_wpm=NATIVE_TARGET_WPM):
 # If the first native take misses cadence, adjust the stop floor proportionally
 # for each bounded retry. Keep the adjustment bounded to avoid runaway
 # durations; the waveform WPM gate remains authoritative.
 base=int(base_min_len)
 try: rate=float(measured_wpm); target=float(target_wpm)
 except (TypeError,ValueError,OverflowError): raise ValueError("Cadence values must be numeric.")
 if base<2 or not math.isfinite(rate) or not math.isfinite(target) or rate<=0 or target<=0:
  raise ValueError("Native token adaptation requires positive finite values.")
 # Damped proportional control avoids the large cadence oscillation observed in run 53167364194 (158.0 -> 126.9 -> 169.3 -> 121.2 WPM).
 factor=min(1.25,max(0.75,math.sqrt(rate/target)))
 return max(2,math.ceil(base*factor))

def narration_pace_is_acceptable(wpm, min_wpm=125, max_wpm=138):
 # This is a hard acceptance check on the native waveform; it never alters audio.
 try:
  value=float(wpm)
 except (TypeError,ValueError):
  return False
 return math.isfinite(value) and min_wpm <= value <= max_wpm

def narration_pace_with_hold_is_acceptable(word_count,duration,hold_seconds=FINAL_HOLD_SECONDS,max_total_seconds=MAX_RAW_NARRATION_SECONDS,section_pause_count=0,pause_seconds=1.5):
 # Validate speech plus deliberate section pauses and the final end-card hold.
 try:
  words=int(word_count); seconds=float(duration); hold=float(hold_seconds); total=float(max_total_seconds); pauses=int(section_pause_count); pause=float(pause_seconds)
 except (TypeError,ValueError,OverflowError):
  return False
 if words<=0 or not math.isfinite(seconds) or not math.isfinite(hold) or not math.isfinite(total) or not math.isfinite(pause) or seconds<=0 or hold<0 or total<=0 or pauses<0 or pause<0:
  return False
 if seconds+hold+pauses*pause>total: return False
 return narration_pace_is_acceptable(words*60.0/seconds,min_wpm=minimum_native_wpm_for_duration(words,total,hold,pauses,pause))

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
 if current: chunks.append(" ".join(current))
 return chunks

def synthesize(text,target,chunks=None):
 # One uninterrupted native VoxCPM2 take, conditioned on the approved 309 Benjamin reference.
 # Never concatenate independently generated sentences and never time-stretch or pitch-shift.
 import numpy as np
 import torch
 import soundfile as sf
 total_words=count_narration_words(text)
 if total_words==0: raise ValueError("Cannot synthesize an empty narration.")
 if chunks not in (None, [str(text)]):
  raise ValueError("Wealth Factory narration must be synthesized as one continuous take.")
 voice_reference=Path(os.environ.get("WEALTH_FACTORY_BENJAMIN_REFERENCE_WAV", "")).expanduser()
 if not voice_reference.is_file():
  raise RuntimeError("Approved Benjamin voice reference WAV is missing; refusing generic-voice fallback.")
 reference_info=sf.info(str(voice_reference))
 if not 5.0 <= float(reference_info.duration) <= 15.0 or reference_info.channels != 1:
  raise RuntimeError(f"Approved Benjamin voice reference must be 5–15 seconds and mono; got {reference_info.duration:.2f}s/{reference_info.channels} channels.")
 model=load_voxcpm_model()
 control=("(A single French male narrator, mature adult voice, warm low-mid register, "
          "smooth, clean and even vocal texture with natural warmth, no grainy, raspy, buzzy or scratchy edge, "
          "soft controlled consonants and clear but never sharp sibilants, "
          "clear native metropolitan French diction, calm but engaged conversational delivery, "
          "natural audible pauses after each sentence and a longer pause at every ellipsis, "
          "articulate every syllable clearly, steady conversational rhythm around 128 to 132 words per minute, "
          "never rush any phrase, keep the same natural pace throughout, stable pitch and restrained intonation, "
          "no sudden accelerations, no exaggerated slow motion, no theatrical emphasis, no announcer style.) ")
 base_seed=int(os.environ.get("CLIPO_VOICE_SEED","20270102"))
 sample_rate=int(model.tts_model.sample_rate)
 best=None; best_rate=None; attempts=[]
 base_min_len=native_min_tokens_for_pace(total_words)
 minimum_wpm=minimum_native_wpm_for_duration(total_words)
 target_wpm=max(NATIVE_TARGET_WPM,minimum_wpm)
 last_wpm=None
 max_native_tokens=native_max_tokens_for_pace(total_words)
 print(f"VoxCPM2 native length budget: min={base_min_len}, hard max={max_native_tokens} tokens for {total_words} words; target {target_wpm:.1f} WPM; minimum accepted {minimum_wpm:.1f} WPM.",flush=True)
 # One valid native take is sufficient. The stop-head floor targets the cadence
 # before synthesis; up to three bounded adaptive retries are reserved for measured misses.
 for attempt in range(1,MAX_NATIVE_TAKES+1):
  attempt_min_len=base_min_len if last_wpm is None else adaptive_native_min_tokens(base_min_len,last_wpm,target_wpm=target_wpm)
  if attempt_min_len > max_native_tokens:
   raise RuntimeError(f"Adaptive minimum token floor {attempt_min_len} exceeds the safe generation ceiling {max_native_tokens}.")
  candidate=Path(target).with_name(Path(target).stem+f".continuous-candidate-{attempt}.wav")
  try:
   torch.manual_seed(base_seed+attempt*17)
   if torch.cuda.is_available(): torch.cuda.manual_seed_all(base_seed+attempt*17)
   inference_started=time.perf_counter()
   wav=model.generate(text=control+str(text),reference_wav_path=str(voice_reference),cfg_value=2.0,inference_timesteps=10,min_len=attempt_min_len,max_len=max_native_tokens,retry_badcase=False,retry_badcase_max_times=MAX_MODEL_GENERATIONS_PER_NATIVE_TAKE)
   inference_seconds=time.perf_counter()-inference_started
   samples=wav.detach().cpu().numpy() if hasattr(wav,"detach") else np.asarray(wav)
   samples=np.asarray(samples,dtype=np.float32).reshape(-1)
   if samples.size==0: raise RuntimeError("empty waveform")
   sf.write(str(candidate),samples,sample_rate)
   duration=float(sf.info(str(candidate)).duration)
   if not math.isfinite(duration) or duration<=0: raise RuntimeError("invalid waveform duration")
   wpm=total_words*60.0/duration
   attempts.append(f"take {attempt}: {wpm:.1f} WPM; min_len={attempt_min_len}; max_len={max_native_tokens}; inference={inference_seconds:.1f}s")
   print(f"Continuous VoxCPM2 take {attempt}/{MAX_NATIVE_TAKES}: {wpm:.1f} WPM; min_len={attempt_min_len}; max_len={max_native_tokens}; inference {inference_seconds:.1f}s.",flush=True)
   if narration_pace_is_acceptable(wpm,min_wpm=minimum_wpm,max_wpm=138):
    best=candidate; best_rate=wpm
    break
   else:
    last_wpm=wpm
    candidate.unlink(missing_ok=True)
  except Exception as exc:
   candidate.unlink(missing_ok=True)
   # A runtime/model/I/O exception is not a cadence miss. Repeating the full
   # synthesis would reproduce the same failure and waste CPU; fail immediately.
   raise RuntimeError(
    f"VoxCPM2 failed during native take {attempt}/{MAX_NATIVE_TAKES}: "
    f"{type(exc).__name__}: {exc}. No blind retry was attempted."
   ) from exc
 if best is None:
  detail="; ".join(attempts[-3:]) if attempts else "no valid native take was produced"
  raise RuntimeError(f"VoxCPM2 could not produce one continuous Benjamin take inside {minimum_wpm:.1f}–138 WPM after {MAX_NATIVE_TAKES} native attempts: {detail}. No audio was slowed, altered or replaced.")
 os.replace(best,target)
 duration=float(sf.info(str(target)).duration)
 measured=total_words*60.0/duration
 if not narration_pace_is_acceptable(measured,min_wpm=minimum_wpm,max_wpm=138):
  Path(target).unlink(missing_ok=True)
  raise RuntimeError(f"Final continuous narration failed cadence validation: {measured:.1f} WPM; required at least {minimum_wpm:.1f} WPM for the 80-second short-form budget.")
 print(f"Accepted one continuous native VoxCPM2 Benjamin narration at {measured:.1f} WPM; no time-stretch, pitch shift, sentence restarts or inserted gaps.",flush=True)
 return duration

def split_continuous_voice(source,segments,work,transition=0.0,final_hold_seconds=FINAL_HOLD_SECONDS,pause_seconds=1.5):
 # Preserve one native Benjamin take, then insert measured digital silence between editorial sections.
 # Pauses are added after synthesis, so voice identity, pitch and pronunciation remain unchanged.
 paths=[]; durations=[]
 with wave.open(str(source),"rb") as src:
  params=src.getparams(); frames=src.readframes(src.getnframes())
 bytes_per_frame=params.nchannels*params.sampwidth
 frame_count=len(frames)//bytes_per_frame
 if frame_count<=0: raise RuntimeError("Continuous narration WAV is empty.")
 if not segments: raise RuntimeError("No narration segments were supplied.")
 if not math.isfinite(final_hold_seconds) or final_hold_seconds<0 or final_hold_seconds>3:
  raise ValueError("Final CTA hold must be between 0 and 3 seconds.")
 if not math.isfinite(pause_seconds) or pause_seconds<1.5 or pause_seconds>2.0:
  raise ValueError("Editorial section pauses must be between 1.5 and 2.0 seconds.")
 counts=[max(1,len(re.findall(r"\b[\wÀ-ÿ'-]+\b",phrase))) for _,phrase in segments]
 total=sum(counts); rate=params.framerate
 overlap=max(0,int(round(transition*rate/2)))
 original_boundaries=[0]; cumulative=0
 for count in counts[:-1]:
  cumulative+=count; original_boundaries.append(round(frame_count*cumulative/total))
 original_boundaries.append(frame_count)
 silence_frames=int(round(final_hold_seconds*rate))
 silence=bytes(silence_frames*bytes_per_frame)
 pause_frames=int(round(pause_seconds*rate))
 section_pause=bytes(pause_frames*bytes_per_frame)
 expanded=bytearray(); boundaries=[0]
 for i in range(len(segments)):
  start=original_boundaries[i]; end=original_boundaries[i+1]
  expanded.extend(frames[start*bytes_per_frame:end*bytes_per_frame])
  # Insert silence only when the editorial role changes, never between scenes in one section.
  if i<len(segments)-1 and segments[i][0] != segments[i+1][0] and section_pause:
   expanded.extend(section_pause)
  # Keep a separate final CTA end-card hold.
  if i==len(segments)-1 and silence:
   expanded.extend(silence)
  boundaries.append(len(expanded)//bytes_per_frame)
 # The master waveform contains measured section pauses and one final CTA hold;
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

def synthesize_elevenlabs_segment(text,target,character_id,sample_rate,cast_manifest):
 # Explicit, immutable character_id -> voice_id lookup. Never accept a voice_id from episode text.
 if character_id not in {"naya","max","monsieur_frais","elias"}:
  raise ValueError(f"Secondary TTS cannot synthesize character_id {character_id!r}.")
 character=cast_manifest["characters"][character_id]
 voice_id=character["voice_identity"].get("voice_id")
 if not isinstance(voice_id,str) or not voice_id:
  raise RuntimeError(f"No reserved ElevenLabs voice ID for {character_id}.")
 all_ids=[cast_manifest["characters"][key]["voice_identity"].get("voice_id") for key in ("naya","max","monsieur_frais","elias")]
 if len(all_ids)!=len(set(all_ids)) or voice_id not in all_ids:
  raise RuntimeError("Character voice registry has a duplicate or cross-character voice ID.")
 secret_by_character={
  "naya":"ELEVENLABS_API_KEY_NAYA_MAX",
  "max":"ELEVENLABS_API_KEY_NAYA_MAX",
  "monsieur_frais":"ELEVENLABS_API_KEY_MONSIEUR_FRAIS",
  "elias":"ELEVENLABS_API_KEY_ELIAS",
 }
 secret_name=secret_by_character[character_id]
 api_key=os.environ.get(secret_name,"").strip()
 if not api_key:
  raise RuntimeError(f"{secret_name} is not configured in GitHub Actions secrets; {character_id} dialogue is blocked. No generic voice fallback is allowed.")
 if not isinstance(text,str) or not text.strip():
  raise ValueError("Secondary dialogue text cannot be empty.")
 import tempfile
 payload=json.dumps({"text":text.strip(),"model_id":"eleven_v4","language_code":"fr",
                     "voice_settings":{"stability":0.55,"similarity_boost":0.82,"style":0.25,"use_speaker_boost":True}}).encode("utf-8")
 url=f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128"
 request=urllib.request.Request(url,data=payload,headers={"xi-api-key":api_key,"Content-Type":"application/json","Accept":"audio/mpeg"},method="POST")
 mp3=Path(target).with_suffix(".mp3")
 try:
  with urllib.request.urlopen(request,timeout=120) as response:
   if response.status!=200: raise RuntimeError(f"ElevenLabs returned HTTP {response.status} for {character_id}.")
   data=response.read()
  if len(data)<1024: raise RuntimeError(f"ElevenLabs returned an empty or truncated audio body for {character_id}.")
  mp3.write_bytes(data)
  run(["ffmpeg","-v","error","-y","-i",str(mp3),"-ac","1","-ar",str(sample_rate),"-c:a","pcm_s16le",str(target)])
  with wave.open(str(target),"rb") as wav:
   if wav.getnframes()<=0 or wav.getnchannels()!=1 or wav.getframerate()!=sample_rate:
    raise RuntimeError(f"Converted audio format mismatch for {character_id}.")
   duration=wav.getnframes()/wav.getframerate()
  if not math.isfinite(duration) or duration<0.45 or duration>20:
   raise RuntimeError(f"ElevenLabs duration outside safe bounds for {character_id}: {duration:.2f}s.")
  print(f"SECONDARY VOICE PASS: {character_id} -> reserved voice ID {voice_id}; {duration:.2f}s.",flush=True)
  return float(duration)
 except urllib.error.HTTPError as exc:
  detail=exc.read(500).decode("utf-8","replace")
  raise RuntimeError(f"ElevenLabs rejected {character_id} voice request (HTTP {exc.code}): {detail}") from exc
 finally:
  mp3.unlink(missing_ok=True)


def append_wave_silence(path,seconds):
 with wave.open(str(path),"rb") as src:
  params=src.getparams(); frames=src.readframes(src.getnframes())
 silence_frames=int(round(seconds*params.framerate))
 with wave.open(str(path),"wb") as dst:
  dst.setparams(params._replace(nframes=0))
  dst.writeframes(frames+bytes(silence_frames*params.nchannels*params.sampwidth))
 return len(frames)/(params.nchannels*params.sampwidth*params.framerate)+seconds


def assemble_crossfaded_master(paths,target,transition=0.0):
 # Never blend two speakers: concatenate isolated clips at hard boundaries.
 if not paths: raise RuntimeError("Cannot assemble an empty multivoice soundtrack.")
 inputs=sum((["-i",str(path)] for path in paths),[])
 if len(paths)==1:
  graph="[0:a]anull[aout]"
 else:
  joined="".join(f"[{index}:a]" for index in range(len(paths)))
  graph=f"{joined}concat=n={len(paths)}:v=0:a=1[aout]"
 run(["ffmpeg","-v","error","-y",*inputs,"-filter_complex",graph,"-map","[aout]","-ac","1","-c:a","pcm_s16le",str(target)])
 with wave.open(str(target),"rb") as wav:
  duration=wav.getnframes()/wav.getframerate()
 if not math.isfinite(duration) or duration<=0:
  raise RuntimeError("Multivoice master waveform is invalid.")
 return duration


def prepare_multivoice_dialogue(segments,speaker_ids,work,cast_manifest):
 # Student Hustler remains one uninterrupted Benjamin master take. Secondary lines
 # are inserted as isolated ElevenLabs clips; they never share a voice ID.
 from pathlib import Path
 import soundfile as sf
 benjamin_indices=[i for i,speaker in enumerate(speaker_ids) if speaker=="student_hustler"]
 if not benjamin_indices:
  raise RuntimeError("Multivoice dialogue must retain at least one Student Hustler / Benjamin line.")
 benjamin_segments=[segments[i] for i in benjamin_indices]
 benjamin_text=" … ".join(phrase.strip() for _kind,phrase in benjamin_segments)
 benjamin_master=Path(work)/"voice-benjamin-continuous.wav"
 benjamin_duration=synthesize(benjamin_text,benjamin_master)
 benjamin_rate=int(sf.info(str(benjamin_master)).samplerate)
 benjamin_folder=Path(work)/"benjamin-segments"; benjamin_folder.mkdir(parents=True,exist_ok=True)
 benjamin_paths,_=split_continuous_voice(benjamin_master,benjamin_segments,benjamin_folder,transition=0,final_hold_seconds=0)
 by_index=dict(zip(benjamin_indices,benjamin_paths))
 output_paths=[]; durations=[]; benjamin_wpm=count_narration_words(benjamin_text)*60.0/max(benjamin_duration,0.001)
 for index,((kind,phrase),speaker) in enumerate(zip(segments,speaker_ids)):
  if speaker=="student_hustler":
   path=by_index[index]
  else:
   path=Path(work)/f"voice-{speaker}-{index+1:03d}.wav"
   synthesize_elevenlabs_segment(phrase,path,speaker,benjamin_rate,cast_manifest)
  with wave.open(str(path),"rb") as wav:
   if wav.getnchannels()!=1 or wav.getframerate()!=benjamin_rate:
    raise RuntimeError(f"Audio format mismatch for dialogue scene {index+1} ({speaker}).")
   duration=wav.getnframes()/wav.getframerate()
  if duration<0.45:
   raise RuntimeError(f"Dialogue scene {index+1} is too short to align safely.")
  output_paths.append(path); durations.append(duration)
 append_wave_silence(output_paths[-1],FINAL_HOLD_SECONDS)
 durations[-1]+=FINAL_HOLD_SECONDS
 mixed_master=Path(work)/"voice-multivoice-master.wav"
 master_duration=assemble_crossfaded_master(output_paths,mixed_master,transition=0.0)
 print(f"MULTIVOICE TIMELINE PASS: {len(segments)} explicit speaker turns; Benjamin continuous take {benjamin_duration:.2f}s at {benjamin_wpm:.1f} WPM; final mixed master {master_duration:.2f}s.",flush=True)
 return mixed_master,output_paths,durations,benjamin_wpm,benjamin_duration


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


def assemble_segment_wavs(paths,target,final_hold_seconds=FINAL_HOLD_SECONDS):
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
 if style != "explainer-2d":
  raise SystemExit("Wealth Factory production is locked to the canonical explainer-2d visual identity.")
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
 beats=split_script(script)
 raw_dialogue=os.environ.get("VIDEO_DIALOGUE_SEGMENTS","").strip()
 speaker_ids=[]
 if raw_dialogue:
  try: dialogue=json.loads(raw_dialogue)
  except json.JSONDecodeError as exc: raise SystemExit("VIDEO_DIALOGUE_SEGMENTS must be a valid JSON array.") from exc
  if not isinstance(dialogue,list) or not dialogue: raise SystemExit("VIDEO_DIALOGUE_SEGMENTS must be a non-empty array.")
  allowed_speakers={"student_hustler","naya","max","monsieur_frais","elias"}
  segments=[]
  for index,item in enumerate(dialogue,1):
   if not isinstance(item,dict) or not isinstance(item.get("text"),str) or not item["text"].strip():
    raise SystemExit(f"Dialogue segment {index} must contain non-empty text.")
   speaker=item.get("character_id")
   if speaker not in allowed_speakers:
    raise SystemExit(f"Dialogue segment {index} has an unknown or missing character_id.")
   kind=item.get("kind","EXPLICATION")
   if not isinstance(kind,str) or not kind.strip(): raise SystemExit(f"Dialogue segment {index} has an invalid scene kind.")
   segments.append((kind,item["text"].strip())); speaker_ids.append(speaker)
 else:
  segments=[("ACCROCHE",hook)]+[(story_role(x,j,len(beats)),x) for j,x in enumerate(beats)]+[("APPEL À L'ACTION",cta)]
  speaker_ids=["student_hustler"]*len(segments)
 raw_assignments=os.environ.get("VIDEO_CHARACTER_ASSIGNMENTS","[]")
 try: character_assignments=json.loads(raw_assignments)
 except json.JSONDecodeError as exc: raise SystemExit("VIDEO_CHARACTER_ASSIGNMENTS must be a valid JSON array.") from exc
 allowed_characters={"naya","max","monsieur_frais","elias"}
 if raw_dialogue:
  character_assignments=[speaker if speaker!="student_hustler" else None for speaker in speaker_ids]
 elif not isinstance(character_assignments,list) or len(character_assignments)!=len(segments):
  if character_assignments: raise SystemExit(f"Character cameo assignments must contain exactly {len(segments)} entries, one per scene.")
  character_assignments=[None]*len(segments)
 for scene_number,character_id in enumerate(character_assignments,1):
  if character_id is not None and character_id not in allowed_characters:
   raise SystemExit(f"Invalid visual cameo in scene {scene_number}: {character_id!r}. Student Hustler is already the fixed host.")
  if character_id is not None:
   folder={"naya":"naya","max":"max","monsieur_frais":"monsieur-frais","elias":"elias"}[character_id]
   portrait=ROOT/"assets"/"characters"/folder/"portrait.jpg"
   if not portrait.is_file(): raise SystemExit(f"Visual cameo portrait missing for {character_id}: {portrait}")
 multi_voice=any(speaker!="student_hustler" for speaker in speaker_ids)
 if multi_voice:
  if os.environ.get("WEALTH_FACTORY_MULTIVOICE_TEST_ONLY")!="1":
   raise RuntimeError("Secondary dialogue is test-only until its end-to-end voice/face audit is approved.")
  from scripts.check_character_cast import load_cast, validate_dialogue
  cast_manifest=load_cast(ROOT/"config"/"character-cast.json")
  dialogue_for_validation=[{"character_id":speaker,"text":phrase} for speaker,(_kind,phrase) in zip(speaker_ids,segments)]
  validate_dialogue(cast_manifest,dialogue_for_validation,allow_test=True)
  full_voice,wavs,durations,generated_wpm,final_duration=prepare_multivoice_dialogue(segments,speaker_ids,work,cast_manifest)
  source_words=sum(count_narration_words(phrase) for (_kind,phrase),speaker in zip(segments,speaker_ids) if speaker=="student_hustler")
  minimum_wpm=minimum_native_wpm_for_duration(source_words)
  if not narration_pace_is_acceptable(generated_wpm,min_wpm=minimum_wpm,max_wpm=138):
   raise RuntimeError(f"Benjamin continuous take failed cadence gate at {generated_wpm:.1f} WPM.")
 else:
  source_words=sum(count_narration_words(phrase) for _,phrase in segments)
  pause_count=editorial_section_pause_count(segments)
  minimum_wpm=minimum_native_wpm_for_duration(source_words,section_pause_count=pause_count)
  if minimum_wpm>138:
   raise RuntimeError(f"Short-form brief is too long before voice synthesis: {source_words} words require {minimum_wpm:.1f} WPM after {pause_count} editorial pauses; maximum is 138 WPM.")
  full_voice=work/"voice-continuous.wav"
  full_narration=" … ".join(phrase.strip() for _,phrase in segments)
  final_duration=synthesize(full_narration,full_voice)
  wavs,spoken_durations=split_continuous_voice(full_voice,segments,work,transition=0.0,final_hold_seconds=FINAL_HOLD_SECONDS)
  durations=list(spoken_durations)
  generated_wpm=source_words*60.0/max(final_duration,0.001)
  if not narration_pace_is_acceptable(generated_wpm,min_wpm=minimum_wpm,max_wpm=138):
   raise RuntimeError(f"Continuous Benjamin narration failed pre-render short-form duration/cadence gate at {generated_wpm:.1f} WPM; expected {minimum_wpm:.1f}–138 with {pause_count} editorial pauses.")
 # Phrase-level cadence naturally varies inside one continuous native take.
 # Keep a broad local intelligibility floor; the strict 100–138 WPM gate
 # remains enforced on the complete Benjamin narration above.
 scene_pace_ok,scene_pace_detail=scene_narration_pace_is_acceptable(segments,durations,min_wpm=39,max_wpm=186)
 if not scene_pace_ok: raise RuntimeError("Pre-render scene pace gate blocked visual rendering: "+scene_pace_detail)
 print(("Multivoice" if multi_voice else "Continuous Benjamin")+" narration: "+scene_pace_detail,flush=True)
 print(f"One uninterrupted Benjamin VoxCPM2 take: {generated_wpm:.1f} spoken WPM; measured scene boundaries; one {FINAL_HOLD_SECONDS:.1f}s final CTA hold.",flush=True)
 images=[]; photos=[]; footage=[]; footage_records=[]; photos_records=[]; photo_credits=[]; footage_credits=[]; photo_dir=work/"photos"; video_dir=work/"footage"; total=len(segments)
 visual_started=time.perf_counter()
 for i,(kind,phrase) in enumerate(segments,1):
  wp=wavs[i-1]; ip=work/f"scene-{i:03d}.jpg"; images.append(ip)
  # Documentary inserts are interleaved with animated scenes; all external visuals are license-checked.
  visual_context=title+" "+hook+" "+script
  video=fetch_licensed_video(phrase,video_dir,i,visual_context) if (style!="explainer-2d" or is_savings_topic) else None
  if video:
   footage_credits.append({k:v for k,v in video.items() if k!="path"})
  footage_records.append({k:v for k,v in video.items() if k!="path"} if video else None)
  footage.append(video.get("path") if video else None)
  photo=None if (video or style=="explainer-2d") else fetch_licensed_photo(phrase,photo_dir,i,visual_context)
  if photo:
   photo_credits.append({k:v for k,v in photo.items() if k!="path"})
  photos_records.append({k:v for k,v in photo.items() if k!="path"} if photo else None)
  photos.append(photo.get("path") if photo else None)
  make_card(ip,phrase,i,total,title,style,kind,photos[-1])
 print(f"TIMING visual_scene_generation_seconds={time.perf_counter()-visual_started:.2f}",flush=True)
 raw=sum(durations)
 transition=0.0
 final_duration=final_video_duration_from_segments(durations,transition=transition)
 print(f"Scene duration sum={raw:.1f}s; final duration after {len(durations)-1} crossfades={final_duration:.1f}s.",flush=True)
 if final_duration<20: raise SystemExit(f"Voiceover is too short ({final_duration:.1f}s): at least 20 seconds required.")
 if final_duration>MAX_RAW_NARRATION_SECONDS: raise SystemExit(f"Voiceover is too long ({final_duration:.1f}s): short-form limit is {MAX_RAW_NARRATION_SECONDS:.0f} seconds.")
 
 clips=[]; subs=[]; cursor=0.0; audio_cursor=0.0
 timeline_durations=subtitle_timeline_durations(durations,transition)
 clip_render_started=time.perf_counter()
 for i,((kind,phrase),wp,ip,dur,photo,video_path) in enumerate(zip(segments,wavs,images,durations,photos,footage),1):
  clip=work/f"clip-{i:03d}.mp4"; frames=max(1,round(dur*FPS))
  # Alternate camera movement to avoid every scene feeling like the same still card.
  # Punchier camera language: faster push/pull, lateral drift and alternating direction.
  if i % 3 == 1:
   camera=f"zoompan=z='min(zoom+0.0012,1.08)':x='iw/2-(iw/zoom/2)+12*sin(on/27)':y='ih/2-(ih/zoom/2)-8*cos(on/34)':d=1:s={W}x{H}:fps={FPS}"
  elif i % 3 == 2:
   camera=f"zoompan=z='max(1.08-on*0.0012,1.0)':x='iw/2-(iw/zoom/2)-12*sin(on/29)':y='ih/2-(ih/zoom/2)+8*cos(on/34)':d=1:s={W}x{H}:fps={FPS}"
  else:
   camera=f"zoompan=z='min(zoom+0.0012,1.08)':x='iw/2-(iw/zoom/2)+14*sin(on/24)':y='ih/2-(ih/zoom/2)+9*sin(on/29)':d=1:s={W}x{H}:fps={FPS}"
  # Keep each caption to three words max, distributing it only inside its
  # independently synthesized sentence using that sentence's measured WAV duration.
  words=phrase.split()
  chunks=[" ".join(words[k:k+3]) for k in range(0,len(words),3)]
  # Rebalance a one-word tail into two balanced cues without exceeding three words.
  if len(chunks)>1 and len(chunks[-1].split())==1:
   previous=chunks[-2].split()
   chunks[-2]=" ".join(previous[:-1])
   chunks[-1]=previous[-1]+" "+chunks[-1]
  spoken_duration=timeline_durations[i-1]-(FINAL_HOLD_SECONDS if i==total else 0.0)
  elapsed=0.0
  for chunk in chunks:
   share=spoken_duration*len(chunk.split())/max(len(words),1)
   cue_start=audio_cursor+elapsed
   cue_end=audio_cursor+elapsed+share
   subs.extend([str(len(subs)//4+1),f"{stamp(cue_start)} --> {stamp(cue_end)}",chunk,""])
   elapsed+=share
  audio_cursor+=timeline_durations[i-1]
  if should_use_motion_scene(style,is_savings_topic,video_path):
   from motion_scene import render_motion_scene
   render_motion_scene(clip,wp,phrase,i,total,dur,kind,title+" "+hook+" "+script,character_id=character_assignments[i-1])
   clips.append(clip); cursor+=dur-transition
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
   f"drawtext=fontfile='{ffmpeg_font_path()}':text='%':fontsize=76:fontcolor={gold}@0.94:shadowcolor=black@0.5:shadowx=3:shadowy=4:x='120+65*cos(t*1.8)':y='720+75*sin(t*2.1)'",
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
 print(f"TIMING scene_clip_render_seconds={time.perf_counter()-clip_render_started:.2f}",flush=True)
 final=OUT/"clipo-video.mp4"
 (OUT/"subtitles.srt").write_text("\n".join(subs),encoding="utf-8")
 # Cinematic scene changes and matching audio crossfades.
 filters=[]; vprev="0:v"; elapsed=durations[0]
 if transition<=0:
  joined="".join(f"[{j}:v]" for j in range(len(clips)))
  filters.append(f"{joined}concat=n={len(clips)}:v=1:a=0[vconcat]")
  vprev="vconcat"
 else:
  for j in range(1,len(clips)):
   vnext=f"{j}:v"; vout=f"v{j}"
   offset=max(0.0,elapsed-transition)
   effect=["smoothleft","wipeleft","fade","slideup","circleopen"][j%5]
   filters.append(f"[{vprev}][{vnext}]xfade=transition={effect}:duration={transition}:offset={offset:.3f}[{vout}]")
   vprev=vout; elapsed+=durations[j]-transition
 graph=";".join(filters)
 audio="volume=0.80"
 all_inputs=sum((["-i",str(p)] for p in clips),[])
 ass_file=OUT/'subtitles.ass'
 write_ass_subtitles(subs,ass_file)
 filtergraph=graph+f";[{vprev}]eq=gamma=1.30:brightness=-0.015:contrast=1.04:saturation=1.08,drawbox=x=0:y=0:w=36:h=ih:color=0x303F4B:t=fill,drawbox=x=iw-36:y=0:w=36:h=ih:color=0x303F4B:t=fill,drawbox=x=36:y=0:w=24:h=ih:color=0xF5AB52:t=fill,drawbox=x=iw-60:y=0:w=24:h=ih:color=0xF5AB52:t=fill,ass=filename={ass_file},format=yuv420p[vsub];[{len(clips)}:a]{audio},pan=stereo|c0=c0|c1=c0[voice];[{len(clips)+1}:a]volume=0.018[music];[voice][music]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.96[aout]"
 shared_music=os.environ.get("CLIPO_MUSIC_BED","").strip()
 music_path=Path(shared_music) if shared_music and Path(shared_music).is_file() else write_music_bed(work/"original-music-bed.wav",cursor)
 voice_input=["-i",str(full_voice)]
 music_input=["-i",str(music_path)]
 mux_started=time.perf_counter()
 run(["ffmpeg","-y",*all_inputs,*voice_input,*music_input,"-filter_complex",filtergraph,"-map","[vsub]","-map","[aout]","-c:v","libx264","-preset","fast","-profile:v","high","-level:v","4.1","-crf","17","-maxrate","12M","-bufsize","24M","-g","60","-keyint_min","60","-sc_threshold","0","-bf","0","-refs","2","-fps_mode","cfr","-c:a","aac","-b:a","192k","-ar","48000","-ac","2","-movflags","+faststart",str(final)])
 print(f"TIMING final_mux_seconds={time.perf_counter()-mux_started:.2f}",flush=True)
 scene_manifest=[]
 for scene_index,((scene_kind,scene_text),scene_duration,photo_path,video_path,photo_record,video_record) in enumerate(zip(segments,durations,photos,footage,photos_records,footage_records),1):
  source_type="licensed_video" if video_path else ("licensed_photo" if photo_path else "original_animation")
  source_record=video_record if video_path else (photo_record if photo_path else None)
  scene_manifest.append({
   "scene":scene_index,
   "scene_id":f"scene-{scene_index:03d}",
   "role":scene_kind,
   "character_id":speaker_ids[scene_index-1],
   "voice_id":(cast_manifest["characters"][speaker_ids[scene_index-1]]["voice_identity"].get("voice_id") if multi_voice and speaker_ids[scene_index-1]!="student_hustler" else None),
   "narration":scene_text,
   "narration_sha256":hashlib.sha256(scene_text.encode("utf-8")).hexdigest(),
   "duration_seconds":round(scene_duration,2),
   "voice_duration_seconds":round(durations[scene_index-1],2),
   "visual_type":source_type,
   "source":source_record or ({"file":str(photo_path)} if photo_path else {"description":"Original Wealth Factory animated scene"}),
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
 meta={"title":title,"scene_regeneration_supported":True,"scene_regeneration_modes":["semantic","replacement_image"],"duration_seconds":round(cursor,2),"resolution":"1080x1920","fps":FPS,"format":"MP4 / H.264 + AAC","voice":("One uninterrupted native VoxCPM2 Benjamin master take; no voice switching." if not multi_voice else "Test-only multivoice dialogue: one uninterrupted Benjamin master take plus isolated ElevenLabs clips assigned to Naya, Max, Monsieur Frais and Elias by explicit character_id; crossfaded in scene order."),
"voice_attribution":("VoxCPM2 voice-conditioned on the approved Wealth Factory 309 narration reference; the reference WAV is restored privately on the runner and is never committed or included in release artifacts." if not multi_voice else "Benjamin: approved Wealth Factory 309 VoxCPM2 reference. Secondary dialogue: ElevenLabs voice IDs resolved exclusively from config/character-cast.json; no voice ID accepted from episode text."),
"speaker_assignments":[{"scene":index+1,"character_id":speaker_ids[index]} for index in range(len(segments))],
"scenes":len(segments),"unique_motion_fps":30 if style=="explainer-2d" else FPS,"word_count":total_word_count,"style":style,"visuals":("Original Wealth Factory mascot and animated editorial props, with licensed documentary cutaways where a relevant asset passed topic matching; synchronized phrase-level subtitles" if footage_credits or photo_credits else "Original Wealth Factory mascot and topic-specific animated editorial props; synchronized phrase-level subtitles"),"audio_mastering":("Dry original continuous VoxCPM2 Benjamin narration; 1.5s digital silence between editorial sections, no EQ, compression, time-stretch, pitch shift, transition SFX or percussion; static gain trim only; very quiet sustained ambient chord bed and one 1.5s final CTA hold." if not multi_voice else "Benjamin remains a single native VoxCPM2 master take; secondary dialogue uses isolated ElevenLabs clips with explicit immutable character-to-voice mapping; FFmpeg crossfades at scene boundaries; no voice overlap or voice effects; one 1.5s final CTA hold."),"subtitles":"Sentence-level captions with measured audio boundaries, ASS with explicit 1080x1920 PlayRes, 54px lower-third text, 4px outline, 330px bottom safe margin and no opaque panel","photo_credits":photo_credits,"footage_credits":footage_credits,"scene_manifest":scene_manifest,"visual_source_counts":{"licensed_video":sum(1 for x in scene_manifest if x["visual_type"]=="licensed_video"),"licensed_photo":sum(1 for x in scene_manifest if x["visual_type"]=="licensed_photo"),"original_animation":sum(1 for x in scene_manifest if x["visual_type"]=="original_animation")},"transitions":(f"{transition:.2f}s video/audio crossfades between explicit speaker turns; no transition sound effects; Benjamin remains a single continuous native take; 1.5s final CTA hold" if multi_voice else f"{transition:.2f}s hard visual cuts aligned to the deliberate audio section pauses; no transition sound effects; narration remains one continuous native take with 1.5s digital pauses between sections and a 1.5s final CTA hold")}
 (OUT/"metadata.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
 credit_lines=["WEALTH FACTORY — VISUAL SOURCES"]
 for item in footage_credits+photo_credits:
  credit_lines.append(f"{item.get('title','Visuel')} — {item.get('artist','auteur non indiqué')} — {item.get('license','licence non indiquée')} — {item.get('source','')}")
 (OUT/"credits.txt").write_text("\n".join(credit_lines)+"\n",encoding="utf-8")
 print(json.dumps(meta,ensure_ascii=False,indent=2))
if __name__=="__main__":
 try: main()
 except subprocess.CalledProcessError as e:
  print(f"Video renderer error: {e}",file=sys.stderr); raise
