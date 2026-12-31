#!/usr/bin/env python3
"""Clipo cloud renderer: polished French narration + animated editorial motion design."""
from __future__ import annotations
import json, os, re, subprocess, sys, wave, math, hashlib, shutil, time
from pathlib import Path
from textwrap import wrap
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps, ImageEnhance

ROOT=Path(__file__).parent
OUT=Path(os.environ.get("CLIPO_OUTPUT_DIR",str(ROOT/"output")))
W,H,FPS=1080,1920,30
PHOTO_CACHE={}
VIDEO_CACHE={}
PHOTO_USED=set()
# One coherent Wealth Factory identity across every render preset:
# deep navy, clean white and orange; no beige, cream, mint or green variants.
# Locked to the canonical Wealth Factory reference: deep navy, anthracite, orange and white.
# Legacy preset names remain aliases only; they cannot introduce a different visual identity.
PALETTES={
 "explainer-2d":((48,63,75),(37,53,62),(245,171,82),(255,255,255)),
 "navy-gold":((48,63,75),(37,53,62),(245,171,82),(255,255,255)),
 "editorial":((48,63,75),(37,53,62),(245,171,82),(255,255,255)),
 "terminal":((48,63,75),(37,53,62),(245,171,82),(255,255,255)),
 "cinematic":((48,63,75),(37,53,62),(245,171,82),(255,255,255)),
}
def run(args, input_text=None):
 subprocess.run(args,input=input_text,text=True,check=True)
def font(size,bold=False):
 name="DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
 return ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/{name}",size)
def clean(s): return re.sub(r"\s+"," ",s or "").strip()
def split_script(script):
 # Preserve sentence-level story beats. Only split unusually long sentences at clause boundaries;
 # never merge adjacent sentences, because each beat needs its own semantic visual.
 sentences=[clean(x) for x in re.split(r"\n+|(?<=[.!?])\s+(?=[A-Z0-9])",script) if clean(x)]
 out=[]
 for sentence in sentences:
  if len(sentence)<=104:
   out.append(sentence)
   continue
  clauses=[clean(x) for x in re.split(r"(?<=[,;:])\s+",sentence) if clean(x)]
  current=""
  for clause in clauses:
   if current and len(current)+1+len(clause)>104:
    out.append(current); current=clause
   else:
    current=(current+" "+clause).strip()
  if current: out.append(current)
 return out
def story_role(phrase, index, total):
 # Progression narrative française : contexte, idée, mécanisme et conséquence.
 s=phrase.lower()
 if re.search(r"\b(imaginez|exemple|par exemple|supposons|imaginons)\b",s): return "EXEMPLE"
 if re.search(r"\b(donc|résultat|conséquence|cela signifie|en réalité|finalement)\b",s): return "CONSÉQUENCE"
 if re.search(r"\b(définition|désigne|signifie|appelé|appelée|correspond à)\b",s): return "CONCEPT"
 if re.search(r"\b(parce que|puisque|vient de|provoque|entraîne|mécanisme|lorsque|quand)\b",s): return "MÉCANISME"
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
 # Use the approved Student Hustler HD pose; never draw a procedural substitute.
 pose_name={0:"standing",1:"pointing",2:"presenting"}.get(int(pose)%3,"standing")
 asset=ROOT/"assets"/f"student-hustler-{pose_name}-hd.webp"
 try:
  with Image.open(asset) as source:
   source.load()
   if source.format!="WEBP" or (max(source.size)<900 or min(source.size)<250):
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
 f=font(max(12,int(r*.9)),True);d.text((x-r*.36,y-r*.65),"$",font=f,fill=(40,35,28))
def fetch_licensed_photo(phrase,folder,index,context=""):
 import urllib.request, urllib.parse, html
 folder.mkdir(parents=True,exist_ok=True)
 t=phrase.lower()
 context_text=(context or "").lower()
 combined_text=t+" "+context_text
 is_pokemon=any(k in combined_text for k in ("pokemon","pokémon","cartes à collectionner","cartes de collection","trading cards","collectible cards"))
 is_wwii=any(k in context_text for k in ["seconde guerre mondiale","1939–1945","1939-1945","world war ii"])
 if is_pokemon:
  query="Pokémon trading cards collectible card shop store shelves card game retail"; relevant=("pokemon","pokémon","trading card","collectible card","card shop","card store","tcg","card game","booster pack")
 elif any(k in t for k in ["inflation","prix","panier","courses","supermarché","achat","consomm"]):
  query="supermarket shopping groceries"; relevant=("supermarket","grocery","groceries","shopping","market","food","retail","store","shop")
 elif any(k in t for k in ["intérêt","capital","invest","rendement","épargne","placement","bourse","action"]):
  query="stock market finance trading"; relevant=("stock","exchange","trading","financial","finance","money","market","economy","currency")
 elif any(k in t for k in ["banque","crédit","prêt","dette","taux"]):
  query="bank finance building"; relevant=("bank","financial","finance","credit","money","loan","cash")
 elif any(k in t for k in ["entreprise","salaire","travail","revenu","budget","emploi"]):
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
 except Exception as exc: print(f"Photo Commons indisponible scène {index}: {exc}",flush=True)
 return None

def fetch_licensed_video(phrase,folder,index,context=""):
 import urllib.request, urllib.parse, html
 if index%2!=0: return None
 t=phrase.lower()
 context_text=(context or "").lower()
 combined_text=t+" "+context_text
 is_pokemon=any(k in combined_text for k in ("pokemon","pokémon","cartes à collectionner","cartes de collection","trading cards","collectible cards"))
 is_wwii=any(k in context_text for k in ["seconde guerre mondiale","1939–1945","1939-1945","world war ii"])
 folder.mkdir(parents=True,exist_ok=True)
 if is_pokemon: query="Pokémon trading cards collectible card shop store shelves card game retail"
 elif any(k in t for k in ["inflation","prix","panier","courses","supermarché","achat"]): query="supermarket shopping"
 elif any(k in t for k in ["intérêt","capital","invest","rendement","épargne","bourse"]): query="stock market trading"
 elif any(k in t for k in ["banque","crédit","prêt","dette","taux"]): query="bank finance"
 elif any(k in t for k in ["shoah","génocide","déport","juif","persécution","extermination","camp de concentration"]): query="Holocaust Jewish deportation World War II"
 elif any(k in t for k in ["résistance","résistant","maquis","sabotage"]): query="French Resistance World War II"
 elif any(k in t for k in ["libération","libéré","paris 1944","débarquement"]): query="Liberation of France Paris 1944"
 elif any(k in t for k in ["pologne","polon","invasion","1939"]): query="Invasion of Poland 1939 World War II"
 elif any(k in t for k in ["occupation","vichy","pénurie","rationnement","collaboration","1940"]): query="France German occupation Vichy 1940"
 elif any(k in t for k in ["guerre","naz","allemagne","armée","front","bombard","1945","reconstruction"]): query="World War II Europe 1939 1945"
 elif any(k in t for k in ["entreprise","salaire","travail","revenu","budget"]): query="office workplace"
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
    license_name=html.unescape(re.sub("<[^>]+>","",meta.get("LicenseShortName",{}).get("value","")))
    url=info.get("url",""); match=re.search(r"\.(webm|ogv|mp4)(?:\?|$)",url,re.I)
    if not match or not re.search(r"CC0|Public domain|CC BY(?:-SA)?(?:\s|$)",license_name,re.I): continue
    if info.get("size",0)>30_000_000: continue
    valid.append((url,match.group(1).lower(),info,meta,license_name,page))
   VIDEO_CACHE[query]=valid
  if valid:
   url,ext,info,meta,license_name,page=valid[(index//2-1)%len(valid)]
   path=target.with_suffix("."+ext)
   with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"ClipoVideoRenderer/1.0"}),timeout=30) as response: raw=response.read(30_000_001)
   if len(raw)>30_000_000 or len(raw)<100_000: return None
   path.write_bytes(raw)
   try: seconds=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","default=nw=1:nk=1",str(path)],text=True,timeout=12).strip())
   except Exception: path.unlink(missing_ok=True); return None
   if seconds<4: path.unlink(missing_ok=True); return None
   return {"path":str(path),"title":page.get("title",""),"license":license_name,"artist":html.unescape(re.sub("<[^>]+>","",meta.get("Artist",{}).get("value",""))),"license_url":meta.get("LicenseUrl",{}).get("value",""),"source":info.get("descriptionurl","")}
 except Exception as exc: print(f"Vidéo Commons indisponible scène {index}: {exc}",flush=True)
 return None

def make_explainer_card(path,text,index,total,title,kind):
 # Bright Wealth Factory treatment: clean white, sky blue and signature orange.
 bg=(250,253,255); ink=(4,20,39); orange=(255,126,56); blue=(52,151,219)
 im=Image.new("RGB",(W,H),bg); d=ImageDraw.Draw(im,"RGBA")
 is_english="english" in os.environ.get("VIDEO_AUDIENCE","").lower()
 # Airy skyline with a clear blue daylight wash.
 d.rectangle((0,0,W,1320),fill=(242,249,255,255))
 for x in range(0,W,150):
  hh=220+(x//150%3)*55
  d.rectangle((x,1190-hh,x+105,1190),fill=(221,239,251,255))
  for wx in range(x+20,x+90,34):
   for wy in range(1240-hh,1160,65):
    d.rectangle((wx,wy,wx+12,wy+22),fill=(250,253,255,255))
 d.rectangle((0,1320,W,H),fill=(232,244,252,255))
 d.line((0,1320,W,1320),fill=(180,211,233,255),width=5)
 d.text((62,54),("WEALTH FACTORY  /  EXPLAINED" if is_english else "WEALTH FACTORY  /  EXPLICATION"),font=font(22,True),fill=(37,77,111,255))
 d.rounded_rectangle((62,112,1018,122),radius=5,fill=(213,231,245,255))
 d.rounded_rectangle((62,112,62+int(956*index/max(total,1)),122),radius=5,fill=orange)
 f=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf",76)
 lines=[]; line=""
 for word in text.upper().split():
  candidate=(line+" "+word).strip()
  if d.textbbox((0,0),candidate,font=f)[2]<940: line=candidate
  else:
   if line: lines.append(line)
   line=word
 if line: lines.append(line)
 for j,s in enumerate(lines[:3]):
  d.text((62,190+j*91),s,font=f,fill=ink)
  m=re.search(r"\\d+(?:[,.]\\d+)?%?",s)
  if m:
   xx=62+d.textbbox((0,0),s[:m.start()],font=f)[2]
   d.text((xx,190+j*91),m.group(),font=f,fill=orange)
 t=text.lower()
 # A large, readable prediction-market ticket with a live-looking probability bar.
 d.rounded_rectangle((555,720,1035,1110),radius=34,fill=(255,255,255,255),outline=(190,220,241,255),width=5)
 if any(k in t for k in ["oui","non","contrat","probabil","événement","evenement","résultat","resultat","élection","election","prédire","predire","marché prédictif","prediction market"]):
  d.text((600,770),"CONTRAT D'ÉVÉNEMENT",font=font(25,True),fill=(53,94,130,255))
  d.rounded_rectangle((600,835,980,935),radius=22,fill=(232,246,255,255),outline=blue,width=3)
  d.text((630,860),"OUI",font=font(35,True),fill=ink)
  d.text((850,858),"65¢",font=font(43,True),fill=orange)
  d.rounded_rectangle((600,955,980,1055),radius=22,fill=(248,250,253,255),outline=(205,218,230,255),width=3)
  d.text((630,980),"NON",font=font(35,True),fill=ink)
  d.text((850,978),"35¢",font=font(43,True),fill=blue)
 else:
  d.text((600,770),"PROBABILITÉ DU MARCHÉ",font=font(25,True),fill=(53,94,130,255))
  for j,hh in enumerate((90,150,220,290)):
   xx=635+j*88
   color=orange if j==3 else blue
   d.rounded_rectangle((xx,1050-hh,xx+58,1050),radius=12,fill=(*color,255))
  d.line((625,950,980,735),fill=orange,width=10)
  d.ellipse((955,710,1005,760),fill=orange)
 # Official Student Hustler asset only; no procedural mascot redraw.
 draw_person(d,270,1315,1.05,orange,index)
 label_match=re.search(r"\\d+(?:[,.]\\d+)?\\s?(?:%|¢|\\$|ans?|euros?)?",text,re.I)
 label=label_match.group() if label_match else ("À RETENIR" if kind!="HOOK" else "LE SAVAIS-TU ?")
 d.rounded_rectangle((600,390,970,505),radius=26,fill=(255,255,255,255),outline=orange,width=5)
 d.text((635,420),label.upper(),font=font(42,True),fill=orange)
 d.ellipse((125,1305,420,1345),fill=(4,20,39,20))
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
 is_english="english" in os.environ.get("VIDEO_AUDIENCE","").lower()
 # Stable editorial masthead: consistent margins, restrained archive tag and sequence marker.
 d.rounded_rectangle((54,58,650,132),radius=22,fill=(5,12,22,205),outline=accent,width=2)
 d.text((82,80),"ARCHIVES • 1939–1945" if is_history else ("WEALTH FACTORY  /  EXPLAINED" if is_english else "WEALTH FACTORY  /  EXPLICATION"),font=font(22,True),fill=white)
 d.text((900,82),f"{index:02d} / {total:02d}",font=font(20,True),fill=accent)
 # A legible three-line maximum headline; never squeeze an entire sentence onto one line.
 headline=" ".join(text.split()[:14]).upper()
 f=font(52,True)
 lines=fit_lines(d,headline,f,840)
 while len(lines)>3 and f.size>36:
  f=font(f.size-2,True); lines=fit_lines(d,headline,f,840)
 d.rounded_rectangle((52,1270,1028,1775),radius=34,fill=(5,12,22,218),outline=(226,184,100,190),width=2)
 d.text((92,1312),"REPÈRE HISTORIQUE" if is_history else ("KEY TAKEAWAY" if is_english else "À COMPRENDRE"),font=font(20,True),fill=accent)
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
 is_english="english" in os.environ.get("VIDEO_AUDIENCE","").lower()
 if photo_path and Path(photo_path).exists():
  try:
   photo=Image.open(photo_path).convert("RGB")
   photo=ImageOps.fit(photo,(W,H),method=Image.Resampling.LANCZOS,centering=(.5,.48))
   photo=ImageEnhance.Color(photo).enhance(.92 if is_history else 1.12)
   photo=ImageEnhance.Contrast(photo).enhance(1.18)
   photo=ImageEnhance.Brightness(photo).enhance(.72)
   im=photo
  except Exception as exc: print(f"Photo plein écran ignorée: {exc}",flush=True); photo_path=None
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
 elif any(k in t for k in ["tokenization","tokenized","blockchain","digital token","token","bond","securities","settlement","ledger"]): motif="tokenization"
 elif any(k in t for k in ["inflation","prix","panier","courses","pouvoir d'achat","coût","cher"]): motif="basket"
 elif any(k in t for k in ["intérêt","capital","invest","rendement","épargne","placement","composé"]): motif="growth"
 elif any(k in t for k in ["banque","crédit","prêt","dette","taux"]): motif="bank"
 elif any(k in t for k in ["entreprise","salaire","travail","revenu","budget"]): motif="work"
 elif any(k in t for k in ["risque","perte","baisse","crise","attention"]): motif="risk"
 else: motif=["growth","basket","work","metric"][index%4]
 if photo_path and Path(photo_path).exists():
  d.rounded_rectangle((62,225,1018,1235),radius=48,fill=(4,9,20,35),outline=(*accent,210),width=4)
  d.rounded_rectangle((86,250,450,304),radius=18,fill=(3,8,18,190))
  d.text((108,263),"IMAGE DOCUMENTAIRE",font=font(19,True),fill=(*fg,245))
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
  for x,label,sub in [(190,"1939","INVASION"),(420,"1940","OCCUPATION"),(650,"1944","LIBÉRATION"),(875,"1945","CAPITULATION")]:
   d.ellipse((x-12,1268,x+12,1292),fill=(*accent,255))
   d.text((x-38,1320),label,font=font(34,True),fill=(*fg,255))
   d.text((x-48,1368),sub,font=font(15,True),fill=(*accent,235))
 elif motif=="basket":
  d.line((230,760,310,960,760,960,835,760),fill=(*fg,245),width=24);d.line((275,820,790,820),fill=(*accent,210),width=12)
  for x,h in [(350,150),(475,215),(610,175),(720,240)]:
   d.rounded_rectangle((x,760-h,x+82,760),radius=18,fill=(90,164,133,255),outline=(*fg,130),width=3);d.ellipse((x+15,760-h-32,x+68,760-h+20),fill=(224,100,98,255))
  draw_coin(d,760,490,105,accent);draw_person(d,250,475,.66,accent,index);draw_person(d,835,620,.48,accent,index+1)
  d.rounded_rectangle((480,315,845,420),radius=28,fill=(255,255,255,20),outline=(*accent,190),width=3);d.text((520,343),"SAME BASKET" if is_english else "MÊME PANIER",font=font(29,True),fill=(*fg,255))
 elif motif=="tokenization":
  # Tokenized security: a digital bond certificate linked to a distributed ledger.
  d.rounded_rectangle((230,360,850,900),radius=38,fill=(20,38,61,255),outline=(*accent,245),width=6)
  d.rounded_rectangle((280,420,800,540),radius=24,fill=(8,18,33,255),outline=(*fg,170),width=3)
  d.text((330,452),"TOKENIZED BOND" if is_english else "OBLIGATION TOKENISÉE",font=font(37,True),fill=(*fg,255))
  d.text((325,600),"DIGITAL OWNERSHIP" if is_english else "PROPRIÉTÉ NUMÉRIQUE",font=font(25,True),fill=(*accent,255))
  d.line((320,690,760,690),fill=(*fg,110),width=4)
  for x in (350,500,650,760):
   d.ellipse((x-20,740,x+20,780),fill=(*accent,255),outline=(*fg,220),width=3)
  for x1,x2 in ((370,480),(520,630),(670,740)):
   d.line((x1,760,x2,760),fill=(*accent,210),width=7)
  draw_coin(d,865,430,82,accent);draw_person(d,175,760,.64,accent,1)
 elif motif=="growth":
  for j,h in enumerate([150,260,390,540]):
   x=245+j*150;y=1030-h;d.rounded_rectangle((x,y,x+130,1030),radius=18,fill=(52+j*12,105+j*15,126+j*14,245),outline=(*accent,190),width=3)
   for k in range(j+1):draw_coin(d,x+28+k*35,y-30,18,accent)
  draw_person(d,180,690,.58,accent,1);draw_person(d,900,760,.43,accent,0);d.line((260,850,860,340),fill=(*accent,245),width=15);d.polygon([(860,340),(785,358),(842,420)],fill=(*accent,255))
 elif motif=="bank":
  d.rounded_rectangle((430,480,870,960),radius=35,fill=(27,48,70,255),outline=(*accent,230),width=5);d.polygon([(390,500),(650,320),(910,500)],fill=(*accent,245))
  for x in [500,630,760]:d.rounded_rectangle((x,555,x+70,900),radius=18,fill=(207,216,218,230))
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
  metric=re.search(r"\d+(?:[,.]\d+)?\s?(?:%|$|dollars?)?",text,re.I);value=metric.group(0) if metric else "× 2"
  mf=font(110,True)
  while d.textbbox((0,0),value,font=mf)[2]>420 and mf.size>50:mf=font(mf.size-5,True)
  d.text((475,565),value,font=mf,fill=(*accent,255));d.text((480,730),("KEY FIGURE" if is_english else "LE CHIFFRE CLÉ"),font=font(26,True),fill=(*fg,235))
 d.rounded_rectangle((115,1080,965,1165),radius=25,fill=(255,255,255,16),outline=(*accent,100),width=2)
 d.text((150,1107),"REPÈRES HISTORIQUES" if is_history else (["VISUAL BREAKDOWN","REAL EXAMPLE","KEY TAKEAWAY"][index%3] if is_english else ["DÉCRYPTAGE VISUEL","EXEMPLE CONCRET","À COMPRENDRE"][index%3]),font=font(25,True),fill=(*accent,245))
 # Subtitles are burned once at the final editing stage to avoid duplicate captions.
 d.text((105,1690),"HISTOIRE • ARCHIVES • 1939–1945" if is_history else ("FINANCE • MARKETS • EXPLAINED" if is_english else "FINANCE • ÉCONOMIE • DÉCRYPTAGE"),font=font(22,True),fill=(*fg,175))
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
  d.text((76,18),"COURBE D'ÉVOLUTION",font=font(21,True),fill=(247,244,235,240))
  d.text((cw-180,20),"SIMULATION",font=font(15,True),fill=(226,184,100,235))
  count=max(2,min(len(points),int(2+min(1,frame/88)*(len(points)-2))))
  path=points[:count]
  d.polygon(path+[(path[-1][0],ch-76),(path[0][0],ch-76)],fill=(226,184,100,38))
  d.line(path,fill=(226,184,100,255),width=11,joint="curve")
  x1,y1=path[-1]
  d.ellipse((x1-13,y1-13,x1+13,y1+13),fill=(255,246,216,255),outline=(226,184,100,255),width=4)
  d.line((x1,y1,x1,ch-76),fill=(226,184,100,120),width=2)
  d.text((58,ch-58),"PÉRIODE 1",font=font(14,True),fill=(240,240,240,175))
  d.text((cw-145,ch-58),"PÉRIODE 12",font=font(14,True),fill=(240,240,240,175))
  im.save(folder/f"curve-{frame:03d}.png")
_VOXCPM_MODEL = None
MAX_NATIVE_TAKES = 2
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

NATIVE_TARGET_WPM = 142.0
NATIVE_TOKENS_PER_WORD = 2.36
NATIVE_MAX_TOKEN_MULTIPLIER = 1.50
MAX_RAW_NARRATION_SECONDS = 75.0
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

def minimum_native_wpm_for_duration(word_count,max_total_seconds=MAX_RAW_NARRATION_SECONDS,hold_seconds=FINAL_HOLD_SECONDS):
 words=int(word_count)
 try: total=float(max_total_seconds); hold=float(hold_seconds)
 except (TypeError,ValueError,OverflowError): raise ValueError("Narration duration limits must be numeric.")
 available=total-hold
 if words<=0 or not math.isfinite(total) or not math.isfinite(hold) or total<=0 or hold<0 or available<=0:
  raise ValueError("Narration duration budget is invalid.")
 return max(125.0,words*60.0/available)

def native_min_tokens_for_pace(word_count):
 # Run 53024506139 measured 127.2 WPM at min_len=453 for 172 words.
 # The adaptive correction to target 142 WPM is 406 tokens; use that as the
 # first-take floor so the next run avoids an expensive known-bad first take.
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
 # for the single permitted retry. Keep the adjustment bounded to avoid runaway
 # durations; the waveform WPM gate remains authoritative.
 base=int(base_min_len)
 try: rate=float(measured_wpm); target=float(target_wpm)
 except (TypeError,ValueError,OverflowError): raise ValueError("Cadence values must be numeric.")
 if base<2 or not math.isfinite(rate) or not math.isfinite(target) or rate<=0 or target<=0:
  raise ValueError("Native token adaptation requires positive finite values.")
 factor=min(1.50,max(0.50,rate/target))
 return max(2,math.ceil(base*factor))

def narration_pace_is_acceptable(wpm, min_wpm=125, max_wpm=150):
 # This is a hard acceptance check on the native waveform; it never alters audio.
 try:
  value=float(wpm)
 except (TypeError,ValueError):
  return False
 return math.isfinite(value) and min_wpm <= value <= max_wpm

def narration_pace_with_hold_is_acceptable(word_count,duration,hold_seconds=FINAL_HOLD_SECONDS,max_total_seconds=MAX_RAW_NARRATION_SECONDS):
 # Validate spoken cadence only. A deliberate silent end-card hold is not speech
 # and must never make a correct narration fail its WPM gate.
 try:
  words=int(word_count); seconds=float(duration); hold=float(hold_seconds); total=float(max_total_seconds)
 except (TypeError,ValueError,OverflowError):
  return False
 if words<=0 or not math.isfinite(seconds) or not math.isfinite(hold) or not math.isfinite(total) or seconds<=0 or hold<0 or total<=0:
  return False
 if seconds+hold>total: return False
 return narration_pace_is_acceptable(words*60.0/seconds,min_wpm=minimum_native_wpm_for_duration(words,total,hold))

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
          "clear native metropolitan French diction, calm but engaged conversational delivery, "
          "natural audible pauses after each sentence and a longer pause at every ellipsis, "
          "articulate every syllable clearly, deliberate unhurried rhythm around 125 to 140 words per minute, "
          "never rush any phrase, keep the same natural pace throughout, stable pitch and restrained intonation, "
          "no sudden accelerations, no exaggerated slow motion, no theatrical emphasis, no announcer style.) ")
 base_seed=int(os.environ.get("CLIPO_VOICE_SEED","20261230"))
 sample_rate=int(model.tts_model.sample_rate)
 best=None; best_rate=None; attempts=[]
 base_min_len=native_min_tokens_for_pace(total_words)
 minimum_wpm=minimum_native_wpm_for_duration(total_words)
 target_wpm=max(NATIVE_TARGET_WPM,minimum_wpm)
 last_wpm=None
 max_native_tokens=native_max_tokens_for_pace(total_words)
 print(f"VoxCPM2 native length budget: min={base_min_len}, hard max={max_native_tokens} tokens for {total_words} words; target {target_wpm:.1f} WPM; minimum accepted {minimum_wpm:.1f} WPM.",flush=True)
 # One valid native take is sufficient. The stop-head floor targets the cadence
 # before synthesis; one bounded adaptive retry is reserved for a measured miss.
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
   if narration_pace_is_acceptable(wpm,min_wpm=minimum_wpm,max_wpm=150):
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
  raise RuntimeError(f"VoxCPM2 could not produce one continuous Benjamin take inside {minimum_wpm:.1f}–150 WPM after {MAX_NATIVE_TAKES} native attempts: {detail}. No audio was slowed, altered or replaced.")
 os.replace(best,target)
 duration=float(sf.info(str(target)).duration)
 measured=total_words*60.0/duration
 if not narration_pace_is_acceptable(measured,min_wpm=minimum_wpm,max_wpm=150):
  Path(target).unlink(missing_ok=True)
  raise RuntimeError(f"Final continuous narration failed cadence validation: {measured:.1f} WPM; required at least {minimum_wpm:.1f} WPM for the 75-second output budget.")
 print(f"Accepted one continuous native VoxCPM2 Benjamin narration at {measured:.1f} WPM; no time-stretch, pitch shift, sentence restarts or inserted gaps.",flush=True)
 return duration

def split_continuous_voice(source,segments,work,transition=0.24,final_hold_seconds=FINAL_HOLD_SECONDS):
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
 events = []
 for i in range(0, len(srt_lines), 4):
  block = srt_lines[i:i+4]
  if len(block) < 3 or "-->" not in block[1]:
   continue
  start, end = [part.strip() for part in block[1].split("-->")]
  # One synchronized word per event: the subtitle advances with the narration.
  caption = " ".join(block[2:]).replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
  events.append("Dialogue: 0,{},{},Default,,0,0,0,,{}".format(ass_stamp(start), ass_stamp(end), caption))
 Path(target).write_text(header + "\n".join(events) + "\n", encoding="utf-8")

def create_thumbnail(video_path, target, title):
 # Build a real 1280x720 YouTube thumbnail from a frame of the finished video.
 frame=Path(target).with_suffix(".frame.png")
 run(["ffmpeg","-y","-ss","3","-i",str(video_path),"-frames:v","1","-q:v","2",str(frame)])
 with Image.open(frame) as source:
  source=source.convert("RGB")
  # A portrait frame becomes a cinematic background plus a crisp character panel.
  bg=ImageOps.fit(source,(1280,720),method=Image.Resampling.LANCZOS)
  bg=bg.filter(ImageFilter.GaussianBlur(24))
  bg=ImageEnhance.Brightness(bg).enhance(.34)
  canvas=bg.convert("RGBA")
  panel=ImageOps.fit(source,(500,720),method=Image.Resampling.LANCZOS).convert("RGBA")
  panel=ImageEnhance.Contrast(panel).enhance(1.12)
  canvas.alpha_composite(panel,(0,0))
  shade=Image.new("RGBA",(780,720),(5,12,27,242))
  canvas.alpha_composite(shade,(500,0))
  d=ImageDraw.Draw(canvas)
  gold=(226,184,100,255); white=(250,248,242,255); muted=(177,185,197,255)
  d.rounded_rectangle((555,70,1000,130),radius=24,fill=(226,184,100,34),outline=gold,width=2)
  d.text((580,82),"WEALTH FACTORY",font=font(27,True),fill=(15,17,23,255))
  words=clean(title).upper().split()
  lines=[]; line=""
  f=font(64,True)
  for word in words:
   candidate=(line+" "+word).strip()
   if d.textbbox((0,0),candidate,font=f)[2] <= 660: line=candidate
   else:
    if line: lines.append(line)
    line=word
  if line: lines.append(line)
  while len(lines)>4 and f.size>48:
   f=font(f.size-4,True)
   lines=[]; line=""
   for word in words:
    candidate=(line+" "+word).strip()
    if d.textbbox((0,0),candidate,font=f)[2] <= 660: line=candidate
    else:
     if line: lines.append(line)
     line=word
   if line: lines.append(line)
  y=205
  for i,line in enumerate(lines):
   d.text((555,y),line,font=f,fill=gold if i==len(lines)-1 else white,stroke_width=1,stroke_fill=(0,0,0,150))
   y+=f.size+17
  d.rounded_rectangle((555,600,1110,665),radius=20,fill=(226,184,100,255))
  d.text((590,616),"THE FUTURE OF FINANCE",font=font(27,True),fill=(15,17,23,255))
  canvas.convert("RGB").save(target,"JPEG",quality=94,optimize=True)
 frame.unlink(missing_ok=True)
 return target

def main():
 title=clean(os.environ.get("VIDEO_TITLE","Finance"))
 hook=clean(os.environ.get("VIDEO_HOOK","")); script=os.environ.get("VIDEO_SCRIPT","").strip()
 cta=clean(os.environ.get("VIDEO_CTA","Abonne-toi pour la suite.")); style=os.environ.get("VIDEO_STYLE","explainer-2d")
 is_history=any(k in (title+" "+hook+" "+script).lower() for k in ("seconde guerre mondiale","1939–1945","1939-1945","world war ii","shoah","résistance"))
 if not hook or not script or not cta: raise SystemExit("Titre, accroche, script et CTA obligatoires.")
 words=re.findall(r"\b[\wÀ-ÿ'-]+\b",hook+" "+script+" "+cta)
 total_word_count=len(words)
 if len(words)<30: raise SystemExit(f"Script trop court ({len(words)} mots) : minimum 30.")
 OUT.mkdir(exist_ok=True); work=OUT/"work"; work.mkdir(exist_ok=True)
 PHOTO_USED.clear()
 is_finance_topic=any(k in (title+" "+hook+" "+script).lower() for k in ("finance","bourse","investissement","épargne","trading","économie","argent","marché","money","payment","spend","wallet","financial","transaction","ai agent","payments"))
 curve_dir=work/"curve"
 # The animated chart is only used for finance explainers; don't build 120 PNGs for other subjects.
 # Synthetic charts are disabled unless a scene supplies defined, meaningful data.
 beats=split_script(script)
 segments=[("HOOK",hook)]+[(story_role(x,j,len(beats)),x) for j,x in enumerate(beats)]+[("CALL TO ACTION",cta)]
 durations=[]; wavs=[]; images=[]; photos=[]; footage=[]; photo_credits=[]; footage_credits=[]; photo_dir=work/"photos"; video_dir=work/"footage"; total=len(segments)
 long_form=os.environ.get("CLIPO_VIDEO_FORMAT","short").strip().lower()=="long-form"
 full_voice=work/"voice-continuous.wav"
 full_narration=" … ".join(phrase.strip() for _,phrase in segments)
 synthesize(full_narration,full_voice)
 wavs,durations=split_continuous_voice(full_voice,segments,work,transition=0.0,final_hold_seconds=FINAL_HOLD_SECONDS)
 for i,(kind,phrase) in enumerate(segments,1):
  wp=wavs[i-1]; ip=work/f"scene-{i:03d}.jpg"; images.append(ip)
  # Documentary inserts are interleaved with animated scenes; all external visuals are license-checked.
  visual_context=title+" "+hook+" "+script
  # Long-form lessons use coherent original motion graphics; avoid unrelated stock footage inserts.
  video=fetch_licensed_video(phrase,video_dir,i,visual_context) if style!="explainer-2d" and not long_form else None
  if video: footage_credits.append({k:v for k,v in video.items() if k!="path"})
  footage.append(video.get("path") if video else None)
  photo=None if (video or style=="explainer-2d") else fetch_licensed_photo(phrase,photo_dir,i,visual_context)
  if photo: photo_credits.append({k:v for k,v in photo.items() if k!="path"})
  photos.append(photo.get("path") if photo else None)
  make_card(ip,phrase,i,total,title,style,kind,photos[-1])
 raw=sum(durations)
 long_form=os.environ.get("CLIPO_VIDEO_FORMAT","short").strip().lower()=="long-form"
 min_duration,max_duration=(300,600) if long_form else (20,75)
 if raw<min_duration: raise SystemExit(f"Voix trop courte ({raw:.1f}s) : minimum {min_duration}s pour ce format.")
 if raw>max_duration: raise SystemExit(f"Voix trop longue ({raw:.1f}s) : maximum {max_duration}s pour ce format.")
 
 clips=[]; subs=[]; cursor=0.0; transition=0.0
 motion_only = style=="explainer-2d" and not any(footage)
 motion_video=work/"motion-scenes-silent.mp4"
 motion_proc=None
 if motion_only:
  import motion_scene
  if long_form:
   motion_scene.RATE=15
  from motion_scene import SW, SH, DRAW_SCALE, RATE
  total_frames=sum(max(1,int(math.ceil(d*RATE))) for d in durations)
  motion_proc=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{SW*DRAW_SCALE}x{SH*DRAW_SCALE}","-r",str(RATE),"-i","-",
   "-vf",f"zoompan=z='1.006+0.026*on/{total_frames}+0.0025*sin(on/30*0.85)':x='(iw-iw/zoom)/2+(iw-iw/zoom)*0.12*sin(on/30*0.52)':y='(ih-ih/zoom)/2+(ih-ih/zoom)*0.06*cos(on/30*0.46)':d=1:s={W}x{H}:fps={FPS},format=yuv420p",
   "-an","-c:v","libx264","-preset","ultrafast","-tune","fastdecode","-crf","18","-maxrate","8M","-bufsize","16M","-pix_fmt","yuv420p",str(motion_video)],
   stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 for i,((kind,phrase),wp,ip,dur,photo,video_path) in enumerate(zip(segments,wavs,images,durations,photos,footage),1):
  clip=work/f"clip-{i:03d}.mp4"; frames=max(1,round(dur*FPS))
  # Alternate camera movement to avoid every scene feeling like the same still card.
  # Punchier camera language: faster push/pull, lateral drift and alternating direction.
  if i % 3 == 1:
   camera=f"zoompan=z='min(zoom+0.0019,1.15)':x='iw/2-(iw/zoom/2)+34*sin(on/27)':y='ih/2-(ih/zoom/2)-22*cos(on/34)':d=1:s={W}x{H}:fps={FPS}"
  elif i % 3 == 2:
   camera=f"zoompan=z='max(1.15-on*0.0017,1.0)':x='iw/2-(iw/zoom/2)-36*sin(on/29)':y='ih/2-(ih/zoom/2)+20*cos(on/34)':d=1:s={W}x{H}:fps={FPS}"
  else:
   camera=f"zoompan=z='min(zoom+0.0018,1.14)':x='iw/2-(iw/zoom/2)+42*sin(on/24)':y='ih/2-(ih/zoom/2)+25*sin(on/29)':d=1:s={W}x{H}:fps={FPS}"
  # Build phrase-level captions from the exact spoken text. Never discard words
  # merely because a short TTS phrase produces a brief cue.
  words=phrase.split()
  spoken_duration=max(0.05,dur-(FINAL_HOLD_SECONDS if i==total else 0.0))
  usable_duration=max(0.05,spoken_duration-(transition if i<total else 0.0))
  groups=[words[index:index+3] for index in range(0,len(words),3)]
  weights=[max(1,sum(len(word.strip(".,;:!?«»\"'()[]")) for word in group)) for group in groups]
  total_weight=max(1,sum(weights)); elapsed=0.0
  for group,weight in zip(groups,weights):
   share=usable_duration*weight/total_weight
   cue_start=cursor+elapsed
   cue_end=cursor+min(usable_duration,elapsed+share)
   if cue_end<=cue_start: cue_end=cue_start+0.03
   caption=" ".join(group)
   subs.extend([str(len(subs)//4+1),f"{stamp(cue_start)} --> {stamp(cue_end)}",caption,""])
   elapsed+=share
  if motion_only:
   from motion_scene import render_motion_scene
   render_motion_scene(clip,wp,phrase,i,total,dur,kind,title+" "+hook+" "+script,writer=motion_proc)
   clips.append(clip); cursor+=dur-transition
   continue
  # Explanatory scenes get a growing chart bar, animated by FFmpeg at render time.
  metrics=re.findall(r"(?<!\w)(?:\d+(?:[.,]\d+)?\s?(?:%|$|\$|k|M|milliards?|millions?)|\d+(?:[.,]\d+)?%?)",phrase,re.I)
  if is_finance_topic and kind=="EXPLICATION" and not metrics:
   camera+=",drawbox=x=130:y=1685:w='min(720,max(0,(t-0.15)*150))':h=24:color=0xE2B864@0.95:t=fill"
  # Animated foreground graphics: floating currency symbols, pulsing markers and a moving ticker.
  # These overlays move independently from the camera, so the scene is no longer a static card with a zoom.
  gold="0xE2B864"
  overlays=(
   f"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:text='WF':fontsize=64:fontcolor={gold}@0.96:shadowcolor=black@0.55:shadowx=4:shadowy=5:x='760+95*sin(t*2.2)':y='300+85*cos(t*1.7)'",
   f"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:text='%':fontsize=76:fontcolor=0x65CFA8@0.94:shadowcolor=black@0.5:shadowx=3:shadowy=4:x='120+65*cos(t*1.8)':y='720+75*sin(t*2.1)'",
   "drawbox=x='70+abs(95*sin(t*1.6))':y=1840:w='260+180*abs(sin(t*1.4))':h=12:color=0xE2B864@0.82:t=fill"
  ) if is_finance_topic else (
   "drawbox=x='70+abs(55*sin(t*1.4))':y=1840:w='180+120*abs(sin(t*1.1))':h=7:color=0xE2B864@0.62:t=fill",
  )
  camera+=(","+",".join(overlays) if overlays else "")+",format=yuv420p"
  live_camera=f"fps={FPS},scale=1200:2134:force_original_aspect_ratio=increase,crop=1200:2134,zoompan=z='min(zoom+0.0008,1.10)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},eq=brightness=0.04:gamma=1.10:contrast=1.04:saturation=1.12,"+",".join(overlays)+",format=yuv420p"
  if video_path and Path(video_path).exists():
   if False: # Charts without explicit data are intentionally disabled.
    graph_input=str(curve_dir/"curve-%03d.png")
    graph_filter=f"[0:v]{live_camera}[base];[2:v]format=rgba[chart];[base][chart]overlay=x=330:y=930:shortest=1,format=yuv420p[v]"
    run(["ffmpeg","-y","-stream_loop","-1","-i",str(video_path),"-i",str(wp),"-stream_loop","-1","-framerate",str(FPS),"-i",graph_input,"-t",f"{dur:.3f}","-filter_complex",graph_filter,"-map","[v]","-map","1:a","-frames:v",str(frames),"-c:v","libx264","-preset","veryfast","-crf","19","-c:a","aac","-b:a","160k","-shortest",str(clip)])
   else:
    run(["ffmpeg","-y","-stream_loop","-1","-i",str(video_path),"-i",str(wp),"-t",f"{dur:.3f}","-vf",live_camera,"-map","0:v","-map","1:a","-frames:v",str(frames),"-c:v","libx264","-preset","veryfast","-crf","19","-c:a","aac","-b:a","160k","-shortest",str(clip)])
  elif False: # Never display a generic unexplained curve.
   graph_input=str(curve_dir/"curve-%03d.png")
   graph_filter=f"[0:v]{camera}[base];[2:v]format=rgba[chart];[base][chart]overlay=x=490:y=900:shortest=1,format=yuv420p[v]"
   run(["ffmpeg","-y","-loop","1","-framerate",str(FPS),"-i",str(ip),"-i",str(wp),"-stream_loop","-1","-framerate",str(FPS),"-i",graph_input,"-t",f"{dur:.3f}","-filter_complex",graph_filter,"-map","[v]","-map","1:a","-frames:v",str(frames),"-c:v","libx264","-preset","veryfast","-crf","19","-c:a","aac","-b:a","160k","-shortest",str(clip)])
  else:
   run(["ffmpeg","-y","-loop","1","-framerate",str(FPS),"-i",str(ip),"-i",str(wp),"-t",f"{dur:.3f}","-vf",camera,"-frames:v",str(frames),"-c:v","libx264","-preset","veryfast","-crf","19","-c:a","aac","-b:a","160k","-shortest",str(clip)])
  clips.append(clip); cursor+=dur-(transition if i>1 else 0)
 final=OUT/"clipo-video.mp4"
 thumbnail=OUT/"thumbnail.jpg"
 if motion_only and motion_proc is not None:
  motion_proc.stdin.close()
  code=motion_proc.wait()
  if code or not motion_video.exists() or motion_video.stat().st_size==0:
   raise RuntimeError(f"Continuous FFmpeg motion render failed (exit {code}).")
 (OUT/"subtitles.srt").write_text("\n".join(subs),encoding="utf-8")
 # Clean hard cuts between fully composed scenes. Short xfade dissolves produced
 # visible double-exposure/ghosting on the mascot and on text-heavy cards.
 concat_inputs="".join(f"[{j}:v][{j}:a]" for j in range(len(clips)))
 graph=f"{concat_inputs}concat=n={len(clips)}:v=1:a=1[vout][aout]"
 vprev="vout"; aprev="aout"
 audio="alimiter=limit=0.92"
 ass_file=OUT/'subtitles.ass'
 write_ass_subtitles(subs,ass_file)
 shared_music=os.environ.get("CLIPO_MUSIC_BED","").strip()
 music_path=Path(shared_music) if shared_music and Path(shared_music).is_file() else write_music_bed(work/"original-music-bed.wav",cursor)
 music_input=["-i",str(music_path)]
 if motion_only:
  # One continuous scene encoder replaces one H.264 encode per scene.
  # The final pass burns captions and mixes narration/music; video is decoded once
  # and encoded once for the publishable master, regardless of scene count.
  audio_inputs=sum((["-i",str(p)] for p in wavs),[])
  voice_labels="".join(f"[{j+1}:a]" for j in range(len(wavs)))
  voice_graph=f"{voice_labels}concat=n={len(wavs)}:v=0:a=1[voice_raw];[voice_raw]{audio},pan=stereo|c0=c0|c1=c0[voice];[{len(wavs)+1}:a]volume=0.23[music_raw];[voice]asplit=2[voice_sc][voice_mix];[music_raw][voice_sc]sidechaincompress=threshold=0.035:ratio=5:attack=18:release=420:makeup=1[ducked_music];[voice_mix][ducked_music]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.94,loudnorm=I=-16:TP=-1.5:LRA=7[aout]"
  run(["ffmpeg","-y","-i",str(motion_video),*audio_inputs,*music_input,"-filter_complex",f"[0:v]eq=brightness=0.07:gamma=1.10:contrast=1.04,ass=filename={ass_file},format=yuv420p[vsub];{voice_graph}","-map","[vsub]","-map","[aout]","-c:v","libx264","-preset","fast","-profile:v","high","-level:v","4.1","-crf","17","-maxrate","12M","-bufsize","24M","-g","60","-keyint_min","60","-sc_threshold","0","-bf","0","-refs","2","-fps_mode","cfr","-c:a","aac","-b:a","192k","-ar","48000","-ac","2","-movflags","+faststart",str(final)])
 else:
  all_inputs=sum((["-i",str(p)] for p in clips),[])
  # Normalize every scene's sample aspect ratio before concat. Some encoders
  # emit a near-1:1 SAR (for example 17072:17073), which FFmpeg concat rejects.
  normalized_video="".join(f"[{j}:v]setsar=1[v{j}];" for j in range(len(clips)))
  concat_inputs="".join(f"[v{j}][{j}:a]" for j in range(len(clips)))
  graph=normalized_video+f"{concat_inputs}concat=n={len(clips)}:v=1:a=1[vout][aout]"
  filtergraph=graph+f";[vout]eq=brightness=0.07:gamma=1.10:contrast=1.04,ass=filename={ass_file},format=yuv420p[vsub];[aout]{audio},pan=stereo|c0=c0|c1=c0[voice];[{len(clips)}:a]volume=0.23[music_raw];[voice]asplit=2[voice_sc][voice_mix];[music_raw][voice_sc]sidechaincompress=threshold=0.035:ratio=5:attack=18:release=420:makeup=1[ducked_music];[voice_mix][ducked_music]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.94,loudnorm=I=-16:TP=-1.5:LRA=7[aout]"
  run(["ffmpeg","-y",*all_inputs,*music_input,"-filter_complex",filtergraph,"-map","[vsub]","-map","[aout]","-c:v","libx264","-preset","fast","-profile:v","high","-level:v","4.1","-crf","17","-maxrate","12M","-bufsize","24M","-g","60","-keyint_min","60","-sc_threshold","0","-bf","0","-refs","2","-fps_mode","cfr","-c:a","aac","-b:a","192k","-ar","48000","-ac","2","-movflags","+faststart",str(final)])
 create_thumbnail(final,thumbnail,title)
 meta={"title":title,"thumbnail":"thumbnail.jpg","audience":os.environ.get("VIDEO_AUDIENCE",""),"series":os.environ.get("VIDEO_SERIES",""),"duration_seconds":round(cursor,2),"resolution":"1080x1920","fps":FPS,"format":"MP4 / H.264 + AAC","voice":"VoxCPM2 continuous French male narration conditioned on the approved Wealth Factory 309 Benjamin reference","voice_attribution":"VoxCPM2 voice-conditioned on the approved Wealth Factory 309 Benjamin sample; reference restored privately from GitHub Actions artifact and excluded from release files.","scenes":len(segments),"unique_motion_fps":30 if style=="explainer-2d" else FPS,"word_count":total_word_count,"style":style,"visuals":("Animation 2D narrative en français, avec décors illustrés, personnages expressifs et palette bleu nuit, blanc et orange." if long_form else "Direction artistique éditoriale française Wealth Factory : animation 2D/2.5D, mascotte officielle, décors narratifs et objets en interaction."),"audio_mastering":"Continuous dry VoxCPM2 Benjamin narration; no sentence-level restarts, time-stretch, pitch shift, voice effects, transition SFX or percussion; light peak protection, very quiet original sustained ambient chord bed, final integrated loudness normalized to -16 LUFS","subtitles":"3-word phrase-level ASS captions with character-weighted timing, 54px lower-third text, 330px bottom safe margin, no opaque panel, exact narration-token validation","photo_credits":photo_credits,"footage_credits":footage_credits,"transitions":"Séquences animées liées au récit; transitions franches entre plans, continuité de mouvement à l’intérieur des plans"}
 (OUT/"metadata.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
 credit_lines=["WEALTH FACTORY — SOURCES VISUELLES"]
 for item in footage_credits+photo_credits:
  credit_lines.append(f"{item.get('title','Visuel')} — {item.get('artist','auteur non indiqué')} — {item.get('license','licence non indiquée')} — {item.get('source','')}")
 (OUT/"credits.txt").write_text("\n".join(credit_lines)+"\n",encoding="utf-8")
 print(json.dumps(meta,ensure_ascii=False,indent=2))
if __name__=="__main__":
 try: main()
 except subprocess.CalledProcessError as e:
  print(f"Erreur moteur vidéo : {e}",file=sys.stderr)
  raise
