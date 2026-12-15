#!/usr/bin/env python3
"""Clipo cloud renderer: polished French narration + animated editorial motion design."""
from __future__ import annotations
import json, os, re, subprocess, sys, wave, math
from pathlib import Path
from textwrap import wrap
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT=Path(__file__).parent
OUT=ROOT/"output"
MODEL=ROOT/"models"/"fr_FR-siwis-medium.onnx"
W,H,FPS=1080,1920,30
PALETTES={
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
 parts=[clean(x) for x in re.split(r"\n+|(?<=[.!?])\s+(?=[A-ZÀ-ÖØ-Þ0-9])",script) if clean(x)]
 out=[]
 for p in parts:
  if len(p)<=118: out.append(p)
  else: out.extend(clean(x) for x in re.split(r"(?<=[.!?])\s+",p) if clean(x))
 return out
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
 skin=(235,183,145);shirt=(65,132,178);rad=int(58*scale)
 d.ellipse((cx-rad,cy-rad,cx+rad,cy+rad),fill=skin,outline=(255,255,255,180),width=max(2,int(4*scale)))
 d.pieslice((cx-rad-3,cy-rad-12,cx+rad+3,cy+rad//2),180,355,fill=(38,31,34))
 eye=max(4,int(8*scale));d.ellipse((cx-22*scale,cy-5*scale,cx-22*scale+eye,cy+4*scale),fill=(34,35,43));d.ellipse((cx+14*scale,cy-5*scale,cx+14*scale+eye,cy+4*scale),fill=(34,35,43))
 d.arc((cx-18*scale,cy+4*scale,cx+20*scale,cy+31*scale),10,165,fill=(126,62,58),width=max(2,int(4*scale)))
 top=cy+rad+int(10*scale);bottom=top+int(235*scale);half=int(94*scale)
 d.rounded_rectangle((cx-half,top,cx+half,bottom),radius=int(38*scale),fill=shirt,outline=(255,255,255,150),width=max(2,int(4*scale)))
 arm=max(12,int(27*scale))
 if pose%2==0:
  d.line((cx-half,top+45*scale,cx-half-75*scale,top-55*scale),fill=skin,width=arm);d.line((cx+half,top+45*scale,cx+half+75*scale,top+145*scale),fill=skin,width=arm)
 else:
  d.line((cx-half,top+45*scale,cx-half-85*scale,top+145*scale),fill=skin,width=arm);d.line((cx+half,top+45*scale,cx+half+60*scale,top-75*scale),fill=skin,width=arm)
 d.line((cx-42*scale,bottom,cx-58*scale,bottom+125*scale),fill=(35,42,58),width=max(16,int(34*scale)));d.line((cx+42*scale,bottom,cx+58*scale,bottom+125*scale),fill=(35,42,58),width=max(16,int(34*scale)))
def draw_coin(d,x,y,r,accent):
 d.ellipse((x-r,y-r,x+r,y+r),fill=(*accent,255),outline=(255,245,210,255),width=max(2,int(r*.08)))
 f=font(max(12,int(r*.9)),True);d.text((x-r*.36,y-r*.65),"€",font=f,fill=(40,35,28))
def make_card(path,text,index,total,title,style,kind):
 top,bottom,accent,fg=PALETTES.get(style,PALETTES["navy-gold"])
 im=Image.new("RGB",(W,H));px=im.load()
 for y in range(H):
  t=y/(H-1);c=tuple(int(top[k]*(1-t)+bottom[k]*t) for k in range(3))
  for x in range(W):px[x,y]=c
 d=ImageDraw.Draw(im,"RGBA")
 # Atmospheric glow and particle field, not a static text slide.
 d.ellipse((520,-180,1320,620),fill=(*accent,24));d.ellipse((-380,980,520,1880),fill=(65,132,180,25))
 rng=__import__("random").Random(index*31+len(text))
 for _ in range(38):
  x=rng.randint(30,1050);y=rng.randint(190,1750);r=rng.randint(2,7);d.ellipse((x-r,y-r,x+r,y+r),fill=(*accent,rng.randint(25,75)))
 d.rounded_rectangle((58,62,420,132),radius=25,fill=(255,255,255,17),outline=(*accent,130),width=2)
 d.ellipse((82,83,108,109),fill=(*accent,255));d.text((128,78),"WEALTH FACTORY",font=font(24,True),fill=(*fg,245))
 d.text((850,86),f"{index:02d}/{total:02d}",font=font(23,True),fill=(*accent,255))
 d.rounded_rectangle((62,164,1018,174),radius=5,fill=(255,255,255,35))
 d.rounded_rectangle((62,164,62+int(956*index/max(total,1)),174),radius=5,fill=(*accent,255))
 # Semantic shot selection from the actual narration.
 t=text.lower()
 if any(k in t for k in ["inflation","prix","panier","courses","pouvoir d'achat","coût","cher"]): motif="basket"
 elif any(k in t for k in ["intérêt","capital","invest","rendement","épargne","placement","composé"]): motif="growth"
 elif any(k in t for k in ["banque","crédit","prêt","dette","taux"]): motif="bank"
 elif any(k in t for k in ["entreprise","salaire","travail","revenu","budget"]): motif="work"
 elif any(k in t for k in ["risque","perte","baisse","crise","attention"]): motif="risk"
 else: motif=["growth","basket","work","metric"][index%4]
 d.rounded_rectangle((62,225,1018,1235),radius=48,fill=(4,9,20,105),outline=(*accent,65),width=2)
 if motif=="basket":
  d.line((230,760,310,960,760,960,835,760),fill=(*fg,245),width=24);d.line((275,820,790,820),fill=(*accent,210),width=12)
  for x,h in [(350,150),(475,215),(610,175),(720,240)]:
   d.rounded_rectangle((x,760-h,x+82,760),radius=18,fill=(90,164,133,255),outline=(*fg,130),width=3);d.ellipse((x+15,760-h-32,x+68,760-h+20),fill=(224,100,98,255))
  draw_coin(d,760,490,105,accent);draw_person(d,250,475,.66,accent,index)
  d.rounded_rectangle((480,315,845,420),radius=28,fill=(255,255,255,20),outline=(*accent,190),width=3);d.text((520,343),"MÊME PANIER",font=font(29,True),fill=(*fg,255))
 elif motif=="growth":
  for j,h in enumerate([150,260,390,540]):
   x=245+j*150;y=1030-h;d.rounded_rectangle((x,y,x+130,1030),radius=18,fill=(52+j*12,105+j*15,126+j*14,245),outline=(*accent,190),width=3)
   for k in range(j+1):draw_coin(d,x+28+k*35,y-30,18,accent)
  draw_person(d,180,690,.58,accent,1);d.line((260,850,860,340),fill=(*accent,245),width=15);d.polygon([(860,340),(785,358),(842,420)],fill=(*accent,255))
 elif motif=="bank":
  d.rounded_rectangle((430,480,870,960),radius=35,fill=(27,48,70,255),outline=(*accent,230),width=5);d.polygon([(390,500),(650,320),(910,500)],fill=(*accent,245))
  for x in [500,630,760]:d.rounded_rectangle((x,555,x+70,900),radius=18,fill=(207,216,218,230))
  d.ellipse((575,660,735,820),outline=(*accent,255),width=20);draw_person(d,220,610,.65,accent,0)
  for x,y in [(350,420),(880,640),(360,930)]:draw_coin(d,x,y,45,accent)
 elif motif=="work":
  draw_person(d,300,480,.68,accent,1);d.rounded_rectangle((420,760,870,970),radius=24,fill=(38,62,81,255),outline=(*accent,190),width=4)
  d.rounded_rectangle((520,660,800,820),radius=20,fill=(18,28,44,255),outline=(*fg,190),width=4);d.line((545,775,770,700),fill=(*accent,255),width=12)
  d.rounded_rectangle((670,410,900,555),radius=22,fill=(255,255,255,22),outline=(*accent,200),width=3);d.text((710,452),"+ €",font=font(55,True),fill=(*accent,255))
 elif motif=="risk":
  d.polygon([(570,320),(900,900),(240,900)],fill=(180,73,75,210),outline=(*accent,255));d.text((500,520),"!",font=font(210,True),fill=(255,247,230,255));draw_person(d,220,620,.62,accent,0)
  for x,y in [(820,400),(340,1020),(880,1040)]:draw_coin(d,x,y,38,accent)
 else:
  draw_person(d,230,620,.72,accent,1);d.rounded_rectangle((420,460,900,850),radius=42,fill=(255,255,255,20),outline=(*accent,230),width=4)
  metric=re.search(r"\d+(?:[,.]\d+)?\s?(?:%|€|euros?)?",text,re.I);value=metric.group(0) if metric else "× 2"
  mf=font(110,True)
  while d.textbbox((0,0),value,font=mf)[2]>420 and mf.size>50:mf=font(mf.size-5,True)
  d.text((475,565),value,font=mf,fill=(*accent,255));d.text((480,730),"LE CHIFFRE CLÉ",font=font(26,True),fill=(*fg,235))
 d.rounded_rectangle((115,1080,965,1165),radius=25,fill=(255,255,255,16),outline=(*accent,100),width=2)
 d.text((150,1107),["DÉCRYPTAGE VISUEL","EXEMPLE CONCRET","À COMPRENDRE"][index%3],font=font(25,True),fill=(*accent,245))
 # Short, bold lower-third captions: visual first, words second.
 lines=fit_lines(d,text,font(47,True),850)
 if len(lines)>3:lines=lines[:2]+["…"]
 yy=1300
 for line in lines:
  d.rounded_rectangle((95,yy-8,985,yy+66),radius=18,fill=(3,8,18,185))
  d.text((125,yy),line,font=font(47,True),fill=(*fg,255),stroke_width=1,stroke_fill=(0,0,0,180));yy+=82
 d.text((105,1690),"FINANCE • ÉCONOMIE • DÉCRYPTAGE",font=font(22,True),fill=(*fg,175))
 d.arc((760,1430,1050,1720),190,345,fill=(*accent,130),width=5)
 im=im.filter(ImageFilter.GaussianBlur(.15));im.save(path,quality=94,optimize=True)

def synthesize(text,target):
 run(["piper","--model",str(MODEL),"--output_file",str(target)],input_text=text)
 with wave.open(str(target),"rb") as w: return w.getnframes()/w.getframerate()
def stamp(sec):
 ms=round(sec*1000); h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000)
 return f"{h:02}:{m:02}:{s:02},{ms:03}"
def main():
 title=clean(os.environ.get("VIDEO_TITLE","Finance"))
 hook=clean(os.environ.get("VIDEO_HOOK","")); script=os.environ.get("VIDEO_SCRIPT","").strip()
 cta=clean(os.environ.get("VIDEO_CTA","Abonne-toi pour la suite.")); style=os.environ.get("VIDEO_STYLE","navy-gold")
 if not MODEL.exists() or not Path(str(MODEL)+".json").exists(): raise SystemExit("Voix française Piper absente.")
 if not hook or not script or not cta: raise SystemExit("Titre, accroche, script et CTA obligatoires.")
 words=re.findall(r"\b[\wÀ-ÿ'-]+\b",hook+" "+script+" "+cta)
 total_word_count=len(words)
 if len(words)<110: raise SystemExit(f"Script trop court ({len(words)} mots) : minimum 110.")
 OUT.mkdir(exist_ok=True); work=OUT/"work"; work.mkdir(exist_ok=True)
 segments=[("HOOK",hook)]+[("EXPLICATION",x) for x in split_script(script)]+[("CTA",cta)]
 durations=[]; wavs=[]; images=[]; total=len(segments)
 for i,(kind,phrase) in enumerate(segments,1):
  wp=work/f"voice-{i:03d}.wav"; ip=work/f"scene-{i:03d}.jpg"
  durations.append(synthesize(phrase,wp)); wavs.append(wp); images.append(ip)
  make_card(ip,phrase,i,total,title,style,kind)
 raw=sum(durations)
 if raw<45: raise SystemExit(f"Voix trop courte ({raw:.1f}s) : développe le script pour viser 55–80s.")
 
 clips=[]; subs=[]; cursor=0.0
 for i,((kind,phrase),wp,ip,dur) in enumerate(zip(segments,wavs,images,durations),1):
  clip=work/f"clip-{i:03d}.mp4"; frames=max(1,round(dur*FPS))
  # Alternate camera movement to avoid every scene feeling like the same still card.
  if i % 2:
   camera=f"zoompan=z='min(zoom+0.00115,1.12)':x='iw/2-(iw/zoom/2)+10*sin(on/70)':y='ih/2-(ih/zoom/2)-5*cos(on/90)':d=1:s={W}x{H}:fps={FPS}"
  else:
   camera=f"zoompan=z='max(1.12-on*0.0010,1.0)':x='iw/2-(iw/zoom/2)-10*sin(on/70)':y='ih/2-(ih/zoom/2)+5*cos(on/90)':d=1:s={W}x{H}:fps={FPS}"
  # Build short, readable subtitle cues; burn them in after all scenes are assembled.
  words=phrase.split()
  chunk_size=4
  chunks=[" ".join(words[k:k+chunk_size]) for k in range(0,len(words),chunk_size)]
  elapsed=0.0
  for chunk in chunks:
   share=dur*len(chunk.split())/max(len(words),1)
   subs.extend([str(len(subs)//4+1),f"{stamp(cursor+elapsed)} --> {stamp(cursor+min(dur,elapsed+share))}",chunk,""])
   elapsed+=share
  # Explanatory scenes get a growing chart bar, animated by FFmpeg at render time.
  metrics=re.findall(r"(?<!\w)(?:\d+(?:[.,]\d+)?\s?(?:%|€|\$|k|M|milliards?|millions?)|\d+(?:[.,]\d+)?%?)",phrase,re.I)
  if kind=="EXPLICATION" and not metrics:
   camera+=",drawbox=x=130:y=1685:w='min(720,max(0,(t-0.15)*150))':h=24:color=0xE2B864@0.95:t=fill"
  camera=camera+",format=yuv420p"
  run(["ffmpeg","-y","-loop","1","-framerate",str(FPS),"-i",str(ip),"-i",str(wp),"-t",f"{dur:.3f}","-vf",camera,"-frames:v",str(frames),"-c:v","libx264","-preset","veryfast","-crf","19","-c:a","aac","-b:a","160k","-shortest",str(clip)])
  clips.append(clip); cursor+=dur
 concat=work/"concat.txt"; concat.write_text("".join(f"file '{p.as_posix()}'\n" for p in clips),encoding="utf-8")
 final=OUT/"clipo-video.mp4"
 (OUT/"subtitles.srt").write_text("\n".join(subs),encoding="utf-8")
 # Broadcast-style voice mastering: remove rumble, tame harshness, compress peaks and normalize loudness.
 audio="highpass=f=75,lowpass=f=14500,equalizer=f=240:t=q:w=1:g=-1.8,equalizer=f=3200:t=q:w=1:g=1.5,acompressor=threshold=0.10:ratio=2.4:attack=18:release=160:makeup=2,alimiter=limit=0.94,loudnorm=I=-16:TP=-1.5:LRA=10"
 run(["ffmpeg","-y","-f","concat","-safe","0","-i",str(concat),"-vf",f"subtitles=filename={OUT / 'subtitles.srt'}:force_style='FontName=DejaVu Sans,FontSize=9,Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H00101010,BorderStyle=1,Outline=2,Shadow=0,Alignment=2,MarginV=70'","-c:v","libx264","-preset","veryfast","-crf","19","-af",audio,"-c:a","aac","-b:a","192k","-ar","48000","-movflags","+faststart",str(final)])
 meta={"title":title,"duration_seconds":round(cursor,2),"resolution":"1080x1920","fps":FPS,"format":"MP4 / H.264 + AAC","voice":"Piper fr_FR-siwis-medium (CC BY 4.0)","voice_attribution":"SIWIS French Speech Synthesis Database, J. Yamagishi et al., University of Edinburgh, 2017, CC BY 4.0, https://doi.org/10.7488/ds/1705","scenes":len(segments),"word_count":total_word_count,"style":style,"visuals":"original illustrated characters, semantic visual metaphors, varied scene layouts, faster camera push/pull and punchy captions","audio_mastering":"high-pass, EQ, compression, peak limiting, -16 LUFS loudness normalization","subtitles":"phrase-level SRT + scene captions"}
 (OUT/"metadata.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
 print(json.dumps(meta,ensure_ascii=False,indent=2))
if __name__=="__main__":
 try: main()
 except subprocess.CalledProcessError as e:
  print(f"Erreur moteur vidéo : {e}",file=sys.stderr); raise
