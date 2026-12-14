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
  if len(p)<=155: out.append(p)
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
def make_card(path,text,index,total,title,style,kind):
 top,bottom,accent,fg=PALETTES.get(style,PALETTES["navy-gold"])
 im=Image.new("RGB",(W,H)); px=im.load()
 for y in range(H):
  t=y/(H-1); c=tuple(int(top[k]*(1-t)+bottom[k]*t) for k in range(3))
  for x in range(W): px[x,y]=c
 d=ImageDraw.Draw(im,"RGBA")
 # Soft technical grid and oversized orbital geometry.
 for x in range(40,W,80): d.line((x,0,x,H),fill=(*accent,9),width=1)
 for y in range(40,H,80): d.line((0,y,W,y),fill=(*accent,8),width=1)
 d.ellipse((650,120,1320,790),outline=(*accent,38),width=3)
 d.ellipse((735,205,1235,705),outline=(*accent,24),width=2)
 d.ellipse((830,300,1140,610),outline=(*accent,17),width=2)
 # Top brand bar.
 d.rounded_rectangle((64,72,1016,158),radius=28,fill=(255,255,255,12),outline=(*accent,100),width=2)
 d.ellipse((91,101,119,129),fill=(*accent,255))
 d.text((140,96),"CLIPO",font=font(31,True),fill=(*fg,255))
 d.text((790,101),"FINANCE / FR",font=font(22,True),fill=(*accent,255))
 # Progress rail.
 d.rounded_rectangle((70,205,82,1580),radius=6,fill=(255,255,255,28))
 d.rounded_rectangle((70,205,82,205+int(1375*index/max(total,1))),radius=6,fill=(*accent,230))
 d.text((112,225),f"{kind}  /  {index:02d}",font=font(25,True),fill=(*accent,255))
 title_lines=fit_lines(d,title.upper(),font(31,True),850)[:2]
 yy=285
 for line in title_lines:
  d.text((110,yy),line,font=font(31,True),fill=(*fg,180)); yy+=44
 # Main statement: clear left-aligned typographic hierarchy.
 panel_top=max(430,yy+70)
 d.rounded_rectangle((104,panel_top,976,1430),radius=42,fill=(1,5,14,100),outline=(*accent,75),width=2)
 d.rounded_rectangle((142,panel_top+44,154,panel_top+164),radius=6,fill=(*accent,255))
 lines=fit_lines(d,text,font(57,True),735)
 if len(lines)>9: lines=lines[:8]+["…"]
 line_h=86; block_h=len(lines)*line_h
 ty=panel_top+190+max(0,(690-block_h)//2)
 for j,line in enumerate(lines):
  col=accent if j==0 and kind=="HOOK" else fg
  d.text((176,ty),line,font=font(57,True),fill=(*col,255),stroke_width=1,stroke_fill=(0,0,0,70))
  ty+=line_h
 # Content-aware finance visual: highlight a real number from the narration.
 metrics=re.findall(r"(?<!\w)(?:\d+(?:[.,]\d+)?\s?(?:%|€|\$|k|M|milliards?|millions?)|\d+(?:[.,]\d+)?%?)",text,re.I)
 base=1510
 if metrics and kind!="CTA":
  metric=metrics[0]
  d.rounded_rectangle((110,base-12,970,base+205),radius=30,fill=(255,255,255,12),outline=(*accent,150),width=2)
  d.text((150,base+18),"CHIFFRE CLÉ",font=font(23,True),fill=(*accent,255))
  mf=font(78,True)
  while d.textbbox((0,0),metric,font=mf)[2]>760 and mf.size>42: mf=font(mf.size-4,True)
  d.text((150,base+62),metric,font=mf,fill=(*fg,255))
  d.text((150,base+160),"À RETENIR",font=font(19,True),fill=(*accent,220))
 elif kind=="HOOK":
  d.text((110,base),"UNE IDÉE À RETENIR",font=font(24,True),fill=(*accent,255))
  for j,h in enumerate([55,90,135,180,235]):
   x=115+j*92
   d.rounded_rectangle((x,base+150-h,x+42,base+150),radius=12,fill=(*accent,170-j*18))
 elif kind=="CTA":
  d.rounded_rectangle((108,base+28,970,base+178),radius=32,outline=(*accent,210),width=3)
  d.text((151,base+77),"PASSE À L'ACTION  →",font=font(34,True),fill=(*accent,255))
 else:
  for j,label in enumerate(["IDÉE","MÉCANISME","IMPACT"]):
   x=112+j*292
   d.rounded_rectangle((x,base+65,x+245,base+155),radius=20,fill=(255,255,255,13),outline=(*accent,105),width=2)
   d.text((x+18,base+94),label,font=font(20,True),fill=(*fg,230))
   if j<2: d.line((x+250,base+110,x+282,base+110),fill=(*accent,210),width=4)
 d.text((110,1780),"APPRENDS  •  COMPRENDS  •  AGIS",font=font(24,True),fill=(*fg,160))
 d.text((890,1780),f"{index:02d}/{total:02d}",font=font(23,True),fill=(*accent,220))
 im=im.filter(ImageFilter.GaussianBlur(0.12))
 im.save(path,quality=95,optimize=True)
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
 if raw<52: raise SystemExit(f"Voix trop courte ({raw:.1f}s) : développe le script pour viser 60–90s.")
 if raw<61.5:
  factor=raw/61.5
  for i,p in enumerate(wavs):
   adj=work/f"slow-{i:03d}.wav"
   run(["ffmpeg","-y","-i",str(p),"-filter:a",f"atempo={factor:.4f}",str(adj)])
   wavs[i]=adj
   with wave.open(str(adj),"rb") as w: durations[i]=w.getnframes()/w.getframerate()
 clips=[]; subs=[]; cursor=0.0
 for i,((kind,phrase),wp,ip,dur) in enumerate(zip(segments,wavs,images,durations),1):
  clip=work/f"clip-{i:03d}.mp4"; frames=max(1,round(dur*FPS))
  # Alternate camera movement to avoid every scene feeling like the same still card.
  if i % 2:
   camera=f"zoompan=z='min(zoom+0.00055,1.07)':x='iw/2-(iw/zoom/2)+10*sin(on/70)':y='ih/2-(ih/zoom/2)-5*cos(on/90)':d=1:s={W}x{H}:fps={FPS}"
  else:
   camera=f"zoompan=z='max(1.07-on*0.00055,1.0)':x='iw/2-(iw/zoom/2)-10*sin(on/70)':y='ih/2-(ih/zoom/2)+5*cos(on/90)':d=1:s={W}x{H}:fps={FPS}"
  # Build short, readable subtitle cues; burn them in after all scenes are assembled.
  words=phrase.split()
  chunk_size=5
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
 run(["ffmpeg","-y","-f","concat","-safe","0","-i",str(concat),"-vf",f"subtitles=filename={OUT / 'subtitles.srt'}:force_style='FontName=DejaVu Sans,FontSize=22,Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H00101010,BorderStyle=1,Outline=3,Shadow=1,Alignment=2,MarginV=260'","-c:v","libx264","-preset","veryfast","-crf","19","-af",audio,"-c:a","aac","-b:a","192k","-ar","48000","-movflags","+faststart",str(final)])
 meta={"title":title,"duration_seconds":round(cursor,2),"resolution":"1080x1920","fps":FPS,"format":"MP4 / H.264 + AAC","voice":"Piper fr_FR-siwis-medium (CC BY 4.0)","voice_attribution":"SIWIS French Speech Synthesis Database, J. Yamagishi et al., University of Edinburgh, 2017, CC BY 4.0, https://doi.org/10.7488/ds/1705","scenes":len(segments),"word_count":total_word_count,"style":style,"visuals":"animated layered editorial motion graphics, per-scene layouts, progress rail, data motifs, slow camera drift","audio_mastering":"high-pass, EQ, compression, peak limiting, -16 LUFS loudness normalization","subtitles":"phrase-level SRT + scene captions"}
 (OUT/"metadata.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")
 print(json.dumps(meta,ensure_ascii=False,indent=2))
if __name__=="__main__":
 try: main()
 except subprocess.CalledProcessError as e:
  print(f"Erreur moteur vidéo : {e}",file=sys.stderr); raise
