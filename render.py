#!/usr/bin/env python3
"""Clipo cloud renderer: polished French narration + animated editorial motion design."""
from __future__ import annotations
import json, os, re, subprocess, sys, wave, math
from pathlib import Path
from textwrap import wrap
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps, ImageEnhance

ROOT=Path(__file__).parent
OUT=Path(os.environ.get("CLIPO_OUTPUT_DIR",str(ROOT/"output")))
MODEL=ROOT/"models"/os.environ.get("CLIPO_VOICE_MODEL","fr_FR-mls-medium.onnx")
VOICE_SPEAKER=int(os.environ.get("CLIPO_VOICE_SPEAKER","0"))
W,H,FPS=1080,1920,30
PHOTO_CACHE={}
VIDEO_CACHE={}
PHOTO_USED=set()
PALETTES={
 "explainer-2d":((247,246,239),(239,238,229),(35,155,91),(24,25,27)),
 "navy-gold":((5,12,27),(13,30,52),(226,184,100),(247,244,235)),
 "editorial":((15,17,23),(38,40,47),(238,224,198),(250,248,242)),
 "terminal":((3,17,17),(7,37,33),(92,230,174),(230,249,241)),
}
def run(args, input_text=None):
 subprocess.run(args,input=input_text,text=True,check=True)
def font(size,bold=False):
 name="DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
 return ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/{name}",size)
def clean(s): return re.sub(r"\s+"," ",s or "").strip()
def split_script(script):
 # Shorter visual beats create more frequent scene changes without chopping words.
 parts=[clean(x) for x in re.split(r"\n+|(?<=[.!?])\s+(?=[A-ZÀ-ÖØ-Þ0-9])",script) if clean(x)]
 out=[]
 for p in parts:
  if len(p)<=38:
   out.append(p); continue
  clauses=[clean(x) for x in re.split(r"(?<=[,;:])\s+",p) if clean(x)]
  for clause in clauses:
   if len(clause)<=38: out.append(clause); continue
   words=clause.split(); chunk=""
   for word in words:
    candidate=(chunk+" "+word).strip()
    if len(candidate)>36 and chunk:
     out.append(chunk); chunk=word
    else: chunk=candidate
   if chunk: out.append(chunk)
 return out
def story_role(phrase, index, total):
 # English narrative beats for Wealth Factory shorts.
 s=phrase.lower()
 if re.search(r"\b(imagine|example|suppose|for instance)\b",s): return "EXAMPLE"
 if re.search(r"\b(therefore|result|consequence|this means|in reality|as a result)\b",s): return "CONSEQUENCE"
 if re.search(r"\b(definition|means|called|is when)\b",s): return "CONCEPT"
 if re.search(r"\b(because|causes|leads to|mechanism|when)\b",s): return "MECHANISM"
 p=index/max(total-1,1)
 if p<.18: return "CONTEXT"
 if p<.38: return "CONCEPT"
 if p<.70: return "EXPLANATION"
 if p<.88: return "CONSEQUENCE"
 return "KEY TAKEAWAY"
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
 # Character illustration with layered silhouette, clothing, expressive face and grounded shadow.
 skin=(238,185,148);skin_shadow=(194,126,101);hair=(38,30,35)
 shirt=(63,126,165) if pose%3 else (112,91,157)
 dark=(27,35,52);white=(250,247,239)
 head=int(63*scale);body_top=cy+head+int(16*scale);body_bottom=body_top+int(250*scale)
 # soft ground shadow
 d.ellipse((cx-150*scale,body_bottom+105*scale,cx+150*scale,body_bottom+145*scale),fill=(0,0,0,65))
 # neck and ears
 d.rounded_rectangle((cx-23*scale,cy+head-4*scale,cx+23*scale,cy+head+45*scale),radius=int(14*scale),fill=skin)
 d.ellipse((cx-head-7*scale,cy-7*scale,cx-head+22*scale,cy+38*scale),fill=skin_shadow)
 d.ellipse((cx+head-22*scale,cy-7*scale,cx+head+7*scale,cy+38*scale),fill=skin_shadow)
 # face
 d.ellipse((cx-head,cy-head,cx+head,cy+head),fill=skin,outline=(255,238,222,255),width=max(2,int(4*scale)))
 # hair cap and side locks
 d.pieslice((cx-head-5*scale,cy-head-12*scale,cx+head+5*scale,cy+head+24*scale),180,360,fill=hair)
 d.polygon([(cx-head,cy-10*scale),(cx-head+8*scale,cy-head*.58),(cx-18*scale,cy-head*.75),(cx+8*scale,cy-head*.95),(cx+36*scale,cy-head*.65),(cx+head,cy-5*scale),(cx+head,cy+25*scale),(cx+head*.7,cy+4*scale),(cx-head*.72,cy+18*scale)],fill=hair)
 eye=max(4,int(7*scale))
 d.ellipse((cx-27*scale,cy-5*scale,cx-27*scale+eye,cy+4*scale),fill=dark)
 d.ellipse((cx+18*scale,cy-5*scale,cx+18*scale+eye,cy+4*scale),fill=dark)
 d.arc((cx-19*scale,cy+9*scale,cx+20*scale,cy+34*scale),8,168,fill=(139,66,65),width=max(2,int(4*scale)))
 # torso, jacket panels and collar
 half=int(104*scale)
 d.rounded_rectangle((cx-half,body_top,cx+half,body_bottom),radius=int(36*scale),fill=shirt,outline=(255,255,255,210),width=max(2,int(4*scale)))
 d.polygon([(cx-27*scale,body_top+5*scale),(cx,body_top+66*scale),(cx-7*scale,body_top+135*scale),(cx-65*scale,body_top+38*scale)],fill=(239,233,218,245))
 d.polygon([(cx+27*scale,body_top+5*scale),(cx,body_top+66*scale),(cx+7*scale,body_top+135*scale),(cx+65*scale,body_top+38*scale)],fill=(225,217,198,245))
 d.line((cx,body_top+70*scale,cx,body_bottom-15*scale),fill=(255,255,255,90),width=max(2,int(3*scale)))
 # arms and hands; alternate expressive gestures
 arm=max(13,int(31*scale))
 if pose%2==0:
  d.line((cx-half+5*scale,body_top+55*scale,cx-half-68*scale,body_top-30*scale),fill=skin,width=arm)
  d.line((cx+half-5*scale,body_top+55*scale,cx+half+75*scale,body_top+155*scale),fill=skin,width=arm)
  d.ellipse((cx-half-82*scale,body_top-48*scale,cx-half-48*scale,body_top-12*scale),fill=skin)
 else:
  d.line((cx-half+5*scale,body_top+55*scale,cx-half-82*scale,body_top+150*scale),fill=skin,width=arm)
  d.line((cx+half-5*scale,body_top+55*scale,cx+half+65*scale,body_top-90*scale),fill=skin,width=arm)
  d.ellipse((cx+half+47*scale,body_top-110*scale,cx+half+83*scale,body_top-74*scale),fill=skin)
 # legs and shoes
 leg=max(18,int(39*scale))
 d.line((cx-45*scale,body_bottom-5*scale,cx-58*scale,body_bottom+105*scale),fill=dark,width=leg)
 d.line((cx+45*scale,body_bottom-5*scale,cx+58*scale,body_bottom+105*scale),fill=dark,width=leg)
 d.rounded_rectangle((cx-92*scale,body_bottom+88*scale,cx-35*scale,body_bottom+125*scale),radius=int(15*scale),fill=(23,27,38))
 d.rounded_rectangle((cx+32*scale,body_bottom+88*scale,cx+92*scale,body_bottom+125*scale),radius=int(15*scale),fill=(23,27,38))
def draw_coin(d,x,y,r,accent):
 d.ellipse((x-r,y-r,x+r,y+r),fill=(*accent,255),outline=(255,245,210,255),width=max(2,int(r*.08)))
 f=font(max(12,int(r*.9)),True);d.text((x-r*.36,y-r*.65),"$",font=f,fill=(40,35,28))
def fetch_licensed_photo(phrase,folder,index,context=""):
 import urllib.request, urllib.parse, html
 folder.mkdir(parents=True,exist_ok=True)
 t=phrase.lower()
 context_text=(context or "").lower()
 is_wwii=any(k in context_text for k in ["seconde guerre mondiale","1939–1945","1939-1945","world war ii"])
 if any(k in t for k in ["inflation","prix","panier","courses","supermarché","achat","consomm"]):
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
 context_text=(context or "").lower()
 is_wwii=any(k in context_text for k in ["seconde guerre mondiale","1939–1945","1939-1945","world war ii"])
 folder.mkdir(parents=True,exist_ok=True)
 t=phrase.lower()
 if any(k in t for k in ["inflation","prix","panier","courses","supermarché","achat"]): query="supermarket shopping"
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
 bg=(247,246,239); ink=(24,25,27); green=(35,155,91)
 im=Image.new("RGB",(W,H),bg); d=ImageDraw.Draw(im,"RGBA")
 # Consistent pale city backdrop and ground plane.
 for x in range(0,W,150):
  hh=220+(x//150%3)*55
  d.rectangle((x,1190-hh,x+105,1190),fill=(229,231,222,255))
  for wx in range(x+20,x+90,34):
   for wy in range(1240-hh,1160,65): d.rectangle((wx,wy,wx+12,wy+22),fill=(247,246,239,220))
 d.rectangle((0,1320,W,H),fill=(239,238,229,255)); d.line((0,1320,W,1320),fill=ink,width=8)
 d.text((62,54),"WEALTH FACTORY  /  EXPLICATION",font=font(22,True),fill=(90,93,88,255))
 d.rounded_rectangle((62,112,1018,122),radius=5,fill=(218,220,210,255))
 d.rounded_rectangle((62,112,62+int(956*index/max(total,1)),122),radius=5,fill=green)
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
   d.text((xx,190+j*91),m.group(),font=f,fill=green)
 # Same mascot throughout all scenes.
 def mascot(cx,base,scale=1):
  top=base-285*scale; rr=48*scale
  d.ellipse((cx-rr,top,cx+rr,top+2*rr),fill=(255,224,197,255),outline=ink,width=5)
  d.pieslice((cx-rr-3,top-9,cx+rr+3,top+45),180,360,fill=ink)
  for ex in (-18,12): d.ellipse((cx+ex,top+38,cx+ex+8,top+47),fill=ink)
  d.arc((cx-15,top+50,cx+15,top+70),5,170,fill=(150,70,65,255),width=3)
  d.rounded_rectangle((cx-63*scale,top+95*scale,cx+63*scale,base-70*scale),radius=24,fill=(38,42,45,255),outline=ink,width=4)
  d.rectangle((cx-13*scale,top+104*scale,cx+13*scale,top+160*scale),fill="white")
  d.line((cx-38*scale,base-65*scale,cx-50*scale,base),fill=ink,width=16)
  d.line((cx+38*scale,base-65*scale,cx+50*scale,base),fill=ink,width=16)
  d.line((cx-58*scale,top+125*scale,cx-112*scale,top+75*scale),fill=(255,224,197,255),width=18)
  d.line((cx+58*scale,top+125*scale,cx+115*scale,top+45*scale),fill=(255,224,197,255),width=18)
 t=text.lower()
 if any(k in t for k in ["mairie","inscri","recensement","document","attestation","papier","permis","bac","concours","liste"]):
  d.polygon([(570,760),(850,590),(1130,760)],fill="white",outline=ink)
  d.rectangle((610,760,1090,1120),fill="white",outline=ink,width=7)
  for xx in (675,805,935): d.rectangle((xx,820,xx+68,1080),fill=(222,231,220,255),outline=ink,width=5)
  d.rectangle((810,965,895,1120),fill=(225,231,222,255),outline=ink,width=5)
  d.rounded_rectangle((330,760,530,1080),radius=12,fill="white",outline=ink,width=6)
  d.text((355,790),"DOSSIER",font=font(23,True),fill=ink)
  for yy in (860,915,970): d.line((360,yy,500,yy),fill=(145,150,143,255),width=5)
  d.line((385,1015,425,1045,485,980),fill=green,width=11)
 else:
  d.rounded_rectangle((570,760,1030,1085),radius=35,fill="white",outline=ink,width=7)
  if any(k in t for k in ["prix","panier","courses","inflation","consomm"]):
   d.arc((650,810,930,1050),0,180,fill=ink,width=15); d.line((665,930,920,930),fill=ink,width=12)
  for j,hh in enumerate((90,150,220,290)):
   xx=650+j*88; d.rounded_rectangle((xx,1030-hh,xx+58,1030),radius=12,fill=(91,165,117,255),outline=ink,width=3)
  d.line((640,960,980,690),fill=green,width=12)
 mascot(270,1315,1.05)
 m=re.search(r"\\d+(?:[,.]\\d+)?\\s?(?:%|$|ans?|dollars?)?",text,re.I)
 label=m.group() if m else ("À RETENIR" if kind!="HOOK" else "LE SAVAIS-TU ?")
 d.rounded_rectangle((600,390,970,505),radius=26,fill="white",outline=green,width=5)
 d.text((635,420),label.upper(),font=font(42,True),fill=green)
 d.ellipse((125,1305,420,1345),fill=(0,0,0,22))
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
 d.text((82,80),"ARCHIVES • 1939–1945" if is_history else "WEALTH FACTORY  /  EXPLICATION",font=font(22,True),fill=white)
 d.text((900,82),f"{index:02d} / {total:02d}",font=font(20,True),fill=accent)
 # A legible three-line maximum headline; never squeeze an entire sentence onto one line.
 headline=" ".join(text.split()[:14]).upper()
 f=font(52,True)
 lines=fit_lines(d,headline,f,840)
 while len(lines)>3 and f.size>36:
  f=font(f.size-2,True); lines=fit_lines(d,headline,f,840)
 d.rounded_rectangle((52,1270,1028,1775),radius=34,fill=(5,12,22,218),outline=(226,184,100,190),width=2)
 d.text((92,1312),"REPÈRE HISTORIQUE" if is_history else "À COMPRENDRE",font=font(20,True),fill=accent)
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
  d.rounded_rectangle((480,315,845,420),radius=28,fill=(255,255,255,20),outline=(*accent,190),width=3);d.text((520,343),"MÊME PANIER",font=font(29,True),fill=(*fg,255))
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
  d.text((475,565),value,font=mf,fill=(*accent,255));d.text((480,730),"LE CHIFFRE CLÉ",font=font(26,True),fill=(*fg,235))
 d.rounded_rectangle((115,1080,965,1165),radius=25,fill=(255,255,255,16),outline=(*accent,100),width=2)
 d.text((150,1107),"REPÈRES HISTORIQUES" if is_history else ["DÉCRYPTAGE VISUEL","EXEMPLE CONCRET","À COMPRENDRE"][index%3],font=font(25,True),fill=(*accent,245))
 # Subtitles are burned once at the final editing stage to avoid duplicate captions.
 d.text((105,1690),"HISTOIRE • ARCHIVES • 1939–1945" if is_history else "FINANCE • ÉCONOMIE • DÉCRYPTAGE",font=font(22,True),fill=(*fg,175))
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
def synthesize(text,target):
 # Preserve the synthesized voice waveform: aggressive post-generation time-stretch
 # introduced metallic consonants and unstable syllables. Use a natural speaking
 # rate at the source, with short sentence pauses; clarity takes priority over speed.
 run(["piper","--model",str(MODEL),"--speaker",str(VOICE_SPEAKER),
      # A slower native speaking rate preserves French consonants and sentence rhythm.
      "--length_scale","0.90","--noise_scale","0.55","--noise_w","0.65",
      "--sentence_silence","0.08","--output_file",str(target)],input_text=text)
 with wave.open(str(target),"rb") as w: return w.getnframes()/w.getframerate()
def write_music_bed(target,duration):
 # Original low-distraction instrumental bed: evolving four-chord harmony,
 # soft bass pulse, muted kick, brushed snare and restrained high-frequency ticks.
 import array, random
 sr=22050; total=max(1,int(duration*sr)); beat=60.0/96.0
 chords=((110.00,164.81,220.00),(87.31,130.81,174.61),(130.81,196.00,261.63),(98.00,146.83,196.00))
 roots=(55.00,43.65,65.41,49.00); rng=random.Random(27); samples=array.array("h")
 for n in range(total):
  t=n/sr; beat_pos=(t/beat)%1.0; beat_no=int(t/beat); bar=(beat_no//4)%4
  chord=chords[bar]; local=t%(beat*4)
  pad=sum(math.sin(2*math.pi*f*t)+.22*math.sin(2*math.pi*f*2*t) for f in chord)*.018
  bass=math.sin(2*math.pi*roots[bar]*t)*(.045+.018*math.sin(2*math.pi*.25*t))
  step=int(local/beat); note=(chord[(step*2)%3]*2)
  phase=(local%beat)/beat
  pluck=math.sin(2*math.pi*note*(local%beat))*math.exp(-phase*7)*.035
  kick_phase=beat_pos
  kick=math.sin(2*math.pi*(48-24*kick_phase)*kick_phase)*math.exp(-kick_phase*18)*.12 if kick_phase<.22 else 0
  backbeat=(beat_no%4 in (1,3))
  snare_phase=beat_pos
  snare=(rng.random()*2-1)*math.exp(-snare_phase*32)*.022 if backbeat and snare_phase<.16 else 0
  hat=(rng.random()*2-1)*.008 if beat_pos<.035 else 0
  fade=min(1.0,t/1.2,max(0.0,(duration-t)/1.8))
  value=max(-.28,min(.28,(pad+bass+pluck+kick+snare+hat)*fade))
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
  caption = " ".join(block[2:]).replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
  events.append("Dialogue: 0,{},{},Default,,0,0,0,,{}".format(ass_stamp(start), ass_stamp(end), caption))
 Path(target).write_text(header + "\n".join(events) + "\n", encoding="utf-8")

def main():
 title=clean(os.environ.get("VIDEO_TITLE","Finance"))
 hook=clean(os.environ.get("VIDEO_HOOK","")); script=os.environ.get("VIDEO_SCRIPT","").strip()
 cta=clean(os.environ.get("VIDEO_CTA","Abonne-toi pour la suite.")); style=os.environ.get("VIDEO_STYLE","explainer-2d")
 is_history=any(k in (title+" "+hook+" "+script).lower() for k in ("seconde guerre mondiale","1939–1945","1939-1945","world war ii","shoah","résistance"))
 if not MODEL.exists() or not Path(str(MODEL)+".json").exists(): raise SystemExit(f"Voice model missing: {MODEL}")
 if not hook or not script or not cta: raise SystemExit("Titre, accroche, script et CTA obligatoires.")
 words=re.findall(r"\b[\wÀ-ÿ'-]+\b",hook+" "+script+" "+cta)
 total_word_count=len(words)
 if len(words)<30: raise SystemExit(f"Script trop court ({len(words)} mots) : minimum 30.")
 OUT.mkdir(exist_ok=True); work=OUT/"work"; work.mkdir(exist_ok=True)
 PHOTO_USED.clear()
 is_finance_topic=any(k in (title+" "+hook+" "+script).lower() for k in ("finance","bourse","investissement","épargne","trading","économie","argent","marché"))
 curve_dir=work/"curve"
 # The animated chart is only used for finance explainers; don't build 120 PNGs for other subjects.
 if is_finance_topic and style!="explainer-2d": make_curve_sequence(curve_dir,seed=len(script))
 beats=split_script(script)
 segments=[("HOOK",hook)]+[(story_role(x,j,len(beats)),x) for j,x in enumerate(beats)]+[("CALL TO ACTION",cta)]
 durations=[]; wavs=[]; images=[]; photos=[]; footage=[]; photo_credits=[]; footage_credits=[]; photo_dir=work/"photos"; video_dir=work/"footage"; total=len(segments)
 for i,(kind,phrase) in enumerate(segments,1):
  wp=work/f"voice-{i:03d}.wav"; ip=work/f"scene-{i:03d}.jpg"
  durations.append(synthesize(phrase,wp)); wavs.append(wp); images.append(ip)
  # Documentary inserts are interleaved with animated scenes; all external visuals are license-checked.
  visual_context=title+" "+hook+" "+script
  video=fetch_licensed_video(phrase,video_dir,i,visual_context) if style!="explainer-2d" else None
  if video: footage_credits.append({k:v for k,v in video.items() if k!="path"})
  footage.append(video.get("path") if video else None)
  photo=None if (video or style=="explainer-2d") else fetch_licensed_photo(phrase,photo_dir,i,visual_context)
  if photo: photo_credits.append({k:v for k,v in photo.items() if k!="path"})
  photos.append(photo.get("path") if photo else None)
  make_card(ip,phrase,i,total,title,style,kind,photos[-1])
 raw=sum(durations)
 if raw<20: raise SystemExit(f"Voix trop courte ({raw:.1f}s) : vise au moins 20 secondes de narration.")
 if raw>75: raise SystemExit(f"Voix trop longue ({raw:.1f}s) : limite du format court fixée à 75 secondes.")
 
 clips=[]; subs=[]; cursor=0.0; transition=0.10
 for i,((kind,phrase),wp,ip,dur,photo,video_path) in enumerate(zip(segments,wavs,images,durations,photos,footage),1):
  clip=work/f"clip-{i:03d}.mp4"; frames=max(1,round(dur*FPS))
  # Alternate camera movement to avoid every scene feeling like the same still card.
  # Punchier camera language: faster push/pull, lateral drift and alternating direction.
  if i % 3 == 1:
   camera=f"zoompan=z='min(zoom+0.0028,1.22)':x='iw/2-(iw/zoom/2)+34*sin(on/27)':y='ih/2-(ih/zoom/2)-22*cos(on/34)':d=1:s={W}x{H}:fps={FPS}"
  elif i % 3 == 2:
   camera=f"zoompan=z='max(1.20-on*0.0024,1.0)':x='iw/2-(iw/zoom/2)-36*sin(on/29)':y='ih/2-(ih/zoom/2)+20*cos(on/34)':d=1:s={W}x{H}:fps={FPS}"
  else:
   camera=f"zoompan=z='min(zoom+0.0025,1.18)':x='iw/2-(iw/zoom/2)+42*sin(on/24)':y='ih/2-(ih/zoom/2)+25*sin(on/29)':d=1:s={W}x{H}:fps={FPS}"
  # Build phrase-level captions from the exact spoken text. Never discard words
  # merely because a short TTS phrase produces a brief cue.
  words=phrase.split()
  chunk_size=4
  chunks=[" ".join(words[k:k+chunk_size]) for k in range(0,len(words),chunk_size)]
  if len(chunks)>1 and len(chunks[-1].split())==1:
   chunks[-2] += " " + chunks[-1]
   chunks.pop()
  usable_duration=max(0.05,dur-(transition if i<total else 0.0))
  elapsed=0.0
  for chunk in chunks:
   share=usable_duration*len(chunk.split())/max(len(words),1)
   cue_start=cursor+elapsed
   cue_end=cursor+min(usable_duration,elapsed+share)
   if cue_end<=cue_start:
    cue_end=cue_start+0.03
   subs.extend([str(len(subs)//4+1),f"{stamp(cue_start)} --> {stamp(cue_end)}",chunk,""])
   elapsed+=share
  if style=="explainer-2d" and not video_path:
   from motion_scene import render_motion_scene
   render_motion_scene(clip,wp,phrase,i,total,dur,kind,title+" "+hook+" "+script)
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
   f"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:text=':fontsize=104:fontcolor={gold}@0.96:shadowcolor=black@0.55:shadowx=4:shadowy=5:x='760+95*sin(t*2.2)':y='300+85*cos(t*1.7)'",
   f"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:text='%':fontsize=76:fontcolor=0x65CFA8@0.94:shadowcolor=black@0.5:shadowx=3:shadowy=4:x='120+65*cos(t*1.8)':y='720+75*sin(t*2.1)'",
   "drawbox=x='70+abs(95*sin(t*1.6))':y=1840:w='260+180*abs(sin(t*1.4))':h=12:color=0xE2B864@0.82:t=fill"
  ) if is_finance_topic else (
   "drawbox=x='70+abs(55*sin(t*1.4))':y=1840:w='180+120*abs(sin(t*1.1))':h=7:color=0xE2B864@0.62:t=fill",
  )
  camera+=(","+",".join(overlays) if overlays else "")+",format=yuv420p"
  live_camera=f"fps={FPS},scale=1200:2134:force_original_aspect_ratio=increase,crop=1200:2134,zoompan=z='min(zoom+0.0008,1.10)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},eq=brightness=-0.16:saturation=1.18,"+",".join(overlays)+",format=yuv420p"
  if video_path and Path(video_path).exists():
   if is_finance_topic and kind=="EXPLICATION" and i%2==0:
    graph_input=str(curve_dir/"curve-%03d.png")
    graph_filter=f"[0:v]{live_camera}[base];[2:v]format=rgba[chart];[base][chart]overlay=x=330:y=930:shortest=1,format=yuv420p[v]"
    run(["ffmpeg","-y","-stream_loop","-1","-i",str(video_path),"-i",str(wp),"-stream_loop","-1","-framerate",str(FPS),"-i",graph_input,"-t",f"{dur:.3f}","-filter_complex",graph_filter,"-map","[v]","-map","1:a","-frames:v",str(frames),"-c:v","libx264","-preset","veryfast","-crf","19","-c:a","aac","-b:a","160k","-shortest",str(clip)])
   else:
    run(["ffmpeg","-y","-stream_loop","-1","-i",str(video_path),"-i",str(wp),"-t",f"{dur:.3f}","-vf",live_camera,"-map","0:v","-map","1:a","-frames:v",str(frames),"-c:v","libx264","-preset","veryfast","-crf","19","-c:a","aac","-b:a","160k","-shortest",str(clip)])
  elif not is_history and kind=="EXPLICATION" and i%2==0 and style!="explainer-2d":
   graph_input=str(curve_dir/"curve-%03d.png")
   graph_filter=f"[0:v]{camera}[base];[2:v]format=rgba[chart];[base][chart]overlay=x=490:y=900:shortest=1,format=yuv420p[v]"
   run(["ffmpeg","-y","-loop","1","-framerate",str(FPS),"-i",str(ip),"-i",str(wp),"-stream_loop","-1","-framerate",str(FPS),"-i",graph_input,"-t",f"{dur:.3f}","-filter_complex",graph_filter,"-map","[v]","-map","1:a","-frames:v",str(frames),"-c:v","libx264","-preset","veryfast","-crf","19","-c:a","aac","-b:a","160k","-shortest",str(clip)])
  else:
   run(["ffmpeg","-y","-loop","1","-framerate",str(FPS),"-i",str(ip),"-i",str(wp),"-t",f"{dur:.3f}","-vf",camera,"-frames:v",str(frames),"-c:v","libx264","-preset","veryfast","-crf","19","-c:a","aac","-b:a","160k","-shortest",str(clip)])
  clips.append(clip); cursor+=dur-(transition if i>1 else 0)
 final=OUT/"clipo-video.mp4"
 (OUT/"subtitles.srt").write_text("\n".join(subs),encoding="utf-8")
 # Cinematic scene changes and matching audio crossfades.
 filters=[]; vprev="0:v"; aprev="0:a"; elapsed=durations[0]
 for j in range(1,len(clips)):
  vnext=f"{j}:v"; anext=f"{j}:a"; vout=f"v{j}"; aout=f"a{j}"
  offset=max(0.0,elapsed-transition)
  effect=["smoothleft","wipeleft","fade","slideup","circleopen"][j%5]
  filters.append(f"[{vprev}][{vnext}]xfade=transition={effect}:duration={transition}:offset={offset:.3f}[{vout}]")
  filters.append(f"[{aprev}][{anext}]acrossfade=d={transition}:c1=tri:c2=tri[{aout}]")
  vprev=vout; aprev=aout; elapsed+=durations[j]-transition
 graph=";".join(filters)
 audio="highpass=f=75,lowpass=f=9500,equalizer=f=180:t=q:w=1:g=0.6,equalizer=f=320:t=q:w=1:g=-1.0,equalizer=f=2800:t=q:w=1:g=1.8,equalizer=f=5200:t=q:w=1:g=0.7,acompressor=threshold=0.12:ratio=2.0:attack=22:release=220:makeup=1.5,alimiter=limit=0.92,loudnorm=I=-16:TP=-1.5:LRA=7"
 all_inputs=sum((["-i",str(p)] for p in clips),[])
 ass_file=OUT/'subtitles.ass'
 write_ass_subtitles(subs,ass_file)
 filtergraph=graph+f";[{vprev}]ass=filename={ass_file},format=yuv420p[vsub];[{aprev}]{audio},pan=stereo|c0=c0|c1=c0[voice];[{len(clips)}:a]volume=0.055[music];[voice][music]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.94,loudnorm=I=-16:TP=-1.5:LRA=7[aout]"
 shared_music=os.environ.get("CLIPO_MUSIC_BED","").strip()
 music_path=Path(shared_music) if shared_music and Path(shared_music).is_file() else write_music_bed(work/"original-music-bed.wav",cursor)
 music_input=["-i",str(music_path)]
 run(["ffmpeg","-y",*all_inputs,*music_input,"-filter_complex",filtergraph,"-map","[vsub]","-map","[aout]","-c:v","libx264","-preset","veryfast","-tune","fastdecode","-profile:v","main","-level:v","4.1","-crf","18","-maxrate","8M","-bufsize","16M","-g","60","-keyint_min","60","-sc_threshold","0","-bf","0","-refs","2","-fps_mode","cfr","-c:a","aac","-b:a","192k","-ar","48000","-ac","2","-movflags","+faststart",str(final)])
 meta={"title":title,"audience":os.environ.get("VIDEO_AUDIENCE",""),"series":os.environ.get("VIDEO_SERIES",""),"duration_seconds":round(cursor,2),"resolution":"1080x1920","fps":FPS,"format":"MP4 / H.264 + AAC","voice":f"Piper {MODEL.name}, speaker {VOICE_SPEAKER}","voice_attribution":"Piper open-source English neural voice model; see model card for voice and license details.","scenes":len(segments),"unique_motion_fps":30 if style=="explainer-2d" else FPS,"word_count":total_word_count,"style":style,"visuals":"Original Wealth Factory mascot in consistent warm retro-anime pixel-art staging; patterned cream backgrounds, topic-specific animated props, expressive body gestures, waveform-synchronized mouth movement, slow cinematic camera motion and synchronized phrase-level subtitles","audio_mastering":"Piper English voice at native length_scale 0.90 with reduced stochastic variation (noise_scale 0.55, noise_w 0.65) and 80 ms sentence pauses; no post-generation time stretch; presence EQ, gentle compression, peak limiting, -16 LUFS narration target and original 96-BPM four-chord instrumental bed with soft percussion mixed under voice, final integrated loudness normalized after music mix","subtitles":"3-word phrase-level captions, ASS with explicit 1080x1920 PlayRes, 54px lower-third text, 4px outline, 330px bottom safe margin and no opaque panel","photo_credits":photo_credits,"footage_credits":footage_credits,"transitions":"0.10s restrained xfade transitions with synchronized audio crossfades"}
 (OUT/"metadata.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
 credit_lines=["WEALTH FACTORY — SOURCES VISUELLES"]
 for item in footage_credits+photo_credits:
  credit_lines.append(f"{item.get('title','Visuel')} — {item.get('artist','auteur non indiqué')} — {item.get('license','licence non indiquée')} — {item.get('source','')}")
 (OUT/"credits.txt").write_text("\n".join(credit_lines)+"\n",encoding="utf-8")
 print(json.dumps(meta,ensure_ascii=False,indent=2))
if __name__=="__main__":
 try: main()
 except subprocess.CalledProcessError as e:
  print(f"Erreur moteur vidéo : {e}",file=sys.stderr); raise
:fontsize=104:fontcolor={gold}@0.96:shadowcolor=black@0.55:shadowx=4:shadowy=5:x='760+95*sin(t*2.2)':y='300+85*cos(t*1.7)'",
   f"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:text='%':fontsize=76:fontcolor=0x65CFA8@0.94:shadowcolor=black@0.5:shadowx=3:shadowy=4:x='120+65*cos(t*1.8)':y='720+75*sin(t*2.1)'",
   "drawbox=x='70+abs(95*sin(t*1.6))':y=1840:w='260+180*abs(sin(t*1.4))':h=12:color=0xE2B864@0.82:t=fill"
  ) if is_finance_topic else (
   "drawbox=x='70+abs(55*sin(t*1.4))':y=1840:w='180+120*abs(sin(t*1.1))':h=7:color=0xE2B864@0.62:t=fill",
  )
  camera+=(","+",".join(overlays) if overlays else "")+",format=yuv420p"
  live_camera=f"fps={FPS},scale=1200:2134:force_original_aspect_ratio=increase,crop=1200:2134,zoompan=z='min(zoom+0.0008,1.10)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},eq=brightness=-0.16:saturation=1.18,"+",".join(overlays)+",format=yuv420p"
  if video_path and Path(video_path).exists():
   if is_finance_topic and kind=="EXPLICATION" and i%2==0:
    graph_input=str(curve_dir/"curve-%03d.png")
    graph_filter=f"[0:v]{live_camera}[base];[2:v]format=rgba[chart];[base][chart]overlay=x=330:y=930:shortest=1,format=yuv420p[v]"
    run(["ffmpeg","-y","-stream_loop","-1","-i",str(video_path),"-i",str(wp),"-stream_loop","-1","-framerate",str(FPS),"-i",graph_input,"-t",f"{dur:.3f}","-filter_complex",graph_filter,"-map","[v]","-map","1:a","-frames:v",str(frames),"-c:v","libx264","-preset","veryfast","-crf","19","-c:a","aac","-b:a","160k","-shortest",str(clip)])
   else:
    run(["ffmpeg","-y","-stream_loop","-1","-i",str(video_path),"-i",str(wp),"-t",f"{dur:.3f}","-vf",live_camera,"-map","0:v","-map","1:a","-frames:v",str(frames),"-c:v","libx264","-preset","veryfast","-crf","19","-c:a","aac","-b:a","160k","-shortest",str(clip)])
  elif not is_history and kind=="EXPLICATION" and i%2==0 and style!="explainer-2d":
   graph_input=str(curve_dir/"curve-%03d.png")
   graph_filter=f"[0:v]{camera}[base];[2:v]format=rgba[chart];[base][chart]overlay=x=490:y=900:shortest=1,format=yuv420p[v]"
   run(["ffmpeg","-y","-loop","1","-framerate",str(FPS),"-i",str(ip),"-i",str(wp),"-stream_loop","-1","-framerate",str(FPS),"-i",graph_input,"-t",f"{dur:.3f}","-filter_complex",graph_filter,"-map","[v]","-map","1:a","-frames:v",str(frames),"-c:v","libx264","-preset","veryfast","-crf","19","-c:a","aac","-b:a","160k","-shortest",str(clip)])
  else:
   run(["ffmpeg","-y","-loop","1","-framerate",str(FPS),"-i",str(ip),"-i",str(wp),"-t",f"{dur:.3f}","-vf",camera,"-frames:v",str(frames),"-c:v","libx264","-preset","veryfast","-crf","19","-c:a","aac","-b:a","160k","-shortest",str(clip)])
  clips.append(clip); cursor+=dur-(transition if i>1 else 0)
 final=OUT/"clipo-video.mp4"
 (OUT/"subtitles.srt").write_text("\n".join(subs),encoding="utf-8")
 # Cinematic scene changes and matching audio crossfades.
 filters=[]; vprev="0:v"; aprev="0:a"; elapsed=durations[0]
 for j in range(1,len(clips)):
  vnext=f"{j}:v"; anext=f"{j}:a"; vout=f"v{j}"; aout=f"a{j}"
  offset=max(0.0,elapsed-transition)
  effect=["smoothleft","wipeleft","fade","slideup","circleopen"][j%5]
  filters.append(f"[{vprev}][{vnext}]xfade=transition={effect}:duration={transition}:offset={offset:.3f}[{vout}]")
  filters.append(f"[{aprev}][{anext}]acrossfade=d={transition}:c1=tri:c2=tri[{aout}]")
  vprev=vout; aprev=aout; elapsed+=durations[j]-transition
 graph=";".join(filters)
 audio="highpass=f=75,lowpass=f=9500,equalizer=f=180:t=q:w=1:g=0.6,equalizer=f=320:t=q:w=1:g=-1.0,equalizer=f=2800:t=q:w=1:g=1.8,equalizer=f=5200:t=q:w=1:g=0.7,acompressor=threshold=0.12:ratio=2.0:attack=22:release=220:makeup=1.5,alimiter=limit=0.92,loudnorm=I=-16:TP=-1.5:LRA=7"
 all_inputs=sum((["-i",str(p)] for p in clips),[])
 ass_file=OUT/'subtitles.ass'
 write_ass_subtitles(subs,ass_file)
 filtergraph=graph+f";[{vprev}]ass=filename={ass_file},format=yuv420p[vsub];[{aprev}]{audio},pan=stereo|c0=c0|c1=c0[voice];[{len(clips)}:a]volume=0.055[music];[voice][music]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.94,loudnorm=I=-16:TP=-1.5:LRA=7[aout]"
 shared_music=os.environ.get("CLIPO_MUSIC_BED","").strip()
 music_path=Path(shared_music) if shared_music and Path(shared_music).is_file() else write_music_bed(work/"original-music-bed.wav",cursor)
 music_input=["-i",str(music_path)]
 run(["ffmpeg","-y",*all_inputs,*music_input,"-filter_complex",filtergraph,"-map","[vsub]","-map","[aout]","-c:v","libx264","-preset","veryfast","-tune","fastdecode","-profile:v","main","-level:v","4.1","-crf","18","-maxrate","8M","-bufsize","16M","-g","60","-keyint_min","60","-sc_threshold","0","-bf","0","-refs","2","-fps_mode","cfr","-c:a","aac","-b:a","192k","-ar","48000","-ac","2","-movflags","+faststart",str(final)])
 meta={"title":title,"audience":os.environ.get("VIDEO_AUDIENCE",""),"series":os.environ.get("VIDEO_SERIES",""),"duration_seconds":round(cursor,2),"resolution":"1080x1920","fps":FPS,"format":"MP4 / H.264 + AAC","voice":f"Piper {MODEL.name}, speaker {VOICE_SPEAKER}","voice_attribution":"Piper open-source English neural voice model; see model card for voice and license details.","scenes":len(segments),"unique_motion_fps":30 if style=="explainer-2d" else FPS,"word_count":total_word_count,"style":style,"visuals":"Original Wealth Factory mascot in consistent warm retro-anime pixel-art staging; patterned cream backgrounds, topic-specific animated props, expressive body gestures, waveform-synchronized mouth movement, slow cinematic camera motion and synchronized phrase-level subtitles","audio_mastering":"Piper English voice at native length_scale 0.90 with reduced stochastic variation (noise_scale 0.55, noise_w 0.65) and 240 ms sentence pauses; no post-generation time stretch; presence EQ, gentle compression, peak limiting, -16 LUFS narration target and original 96-BPM four-chord instrumental bed with soft percussion mixed under voice, final integrated loudness normalized after music mix","subtitles":"3-word phrase-level captions, ASS with explicit 1080x1920 PlayRes, 54px lower-third text, 4px outline, 330px bottom safe margin and no opaque panel","photo_credits":photo_credits,"footage_credits":footage_credits,"transitions":"0.24s varied xfade transitions with synchronized audio crossfades"}
 (OUT/"metadata.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
 credit_lines=["WEALTH FACTORY — SOURCES VISUELLES"]
 for item in footage_credits+photo_credits:
  credit_lines.append(f"{item.get('title','Visuel')} — {item.get('artist','auteur non indiqué')} — {item.get('license','licence non indiquée')} — {item.get('source','')}")
 (OUT/"credits.txt").write_text("\n".join(credit_lines)+"\n",encoding="utf-8")
 print(json.dumps(meta,ensure_ascii=False,indent=2))
if __name__=="__main__":
 try: main()
 except subprocess.CalledProcessError as e:
  print(f"Erreur moteur vidéo : {e}",file=sys.stderr); raise
