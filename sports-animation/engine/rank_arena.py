#!/usr/bin/env python3
"""Original ranked-arena martial-arts comic animation for the Clipo renderer."""
import argparse, json, math, re, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"output"
W,H,FPS=540,960,24
INK=(19,20,27); PAPER=(246,236,211); GOLD=(255,205,66); RED=(237,70,62)
CYAN=(85,211,219); PURPLE=(174,118,232); WHITE=(255,252,242); MUTED=(170,171,180)
FONT="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
REG="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
def font(n,b=True): return ImageFont.truetype(FONT if b else REG,n)
def clamp(x,a=0,b=1): return max(a,min(b,x))
def smooth(x):
 x=clamp(x); return x*x*(3-2*x)
def mix(a,b,t): return a+(b-a)*t
def ease(a,b,t): return mix(a,b,smooth((t-a)/(b-a)))
def txt(d,s,xy,n=20,fill=WHITE,stroke=0):
 d.text(xy,s,font=font(n),fill=fill,stroke_width=stroke,stroke_fill=INK)
def centered(d,s,y,n=24,fill=WHITE):
 box=d.textbbox((0,0),s,font=font(n)); txt(d,s,((W-(box[2]-box[0]))//2,y),n,fill,2)
def line(d,pts,fill,width):
 d.line([(int(x),int(y)) for x,y in pts],fill=INK,width=width+7,joint="curve")
 d.line([(int(x),int(y)) for x,y in pts],fill=fill,width=width,joint="curve")
 r=max(3,width//2)
 for x,y in pts[1:-1]:
  d.ellipse((x-r-3,y-r-3,x+r+3,y+r+3),fill=INK)
  d.ellipse((x-r,y-r,x+r,y+r),fill=fill)
def arena(t,night=False):
 im=Image.new("RGB",(W,H),(18,24,39)); d=ImageDraw.Draw(im)
 # layered tournament arena
 for y in range(0,390,5):
  k=y/390
  col=(int(16+18*k),int(23+12*k),int(40+18*k))
  d.rectangle((0,y,W,y+5),fill=col)
 d.polygon([(0,250),(W,250),(W,690),(0,690)],fill=(33,42,59))
 # distant crowd tiers
 for row in range(4):
  yy=270+row*68
  d.rectangle((0,yy,W,yy+43),fill=(27+row*3,32+row*3,48+row*3))
  for x in range(-10,W+20,22):
   yy2=yy+int(5*math.sin(x*.12+t*1.8+row))
   col=[(190,72,65),(73,160,174),(224,174,76),(122,92,168)][(x//22+row)%4]
   d.ellipse((x,yy2,x+9,yy2+12),fill=col)
 # spotlights
 for x in (80,460):
  d.polygon([(x-20,0),(x+20,0),(x+130,680),(x-130,680)],fill=(45,54,71))
  d.ellipse((x-30,10,x+30,30),fill=(255,238,172))
 # arena platform
 d.polygon([(0,660),(W,660),(W,960),(0,960)],fill=(69,61,61))
 for y in range(690,960,45):
  d.line((0,y,W,y-35),fill=(91,80,78),width=2)
 d.line((0,665,W,665),fill=GOLD,width=6)
 # central sigil
 d.ellipse((150,705,390,945),outline=(125,105,87),width=3)
 d.ellipse((205,760,335,890),outline=(125,105,87),width=2)
 return im
def rank_plate(d,x,y,label,color=GOLD,scale=1):
 w=max(82,int(18*len(label)*scale+28))
 x=int(x-w/2); y=int(y)
 d.rounded_rectangle((x,y,x+w,y+39*scale),radius=int(10*scale),fill=INK,outline=color,width=max(2,int(3*scale)))
 box=d.textbbox((0,0),label,font=font(int(18*scale)))
 d.text((x+(w-(box[2]-box[0]))/2,y+5*scale),label,font=font(int(18*scale)),fill=color)
 d.polygon([(x+w/2-8,y+39*scale),(x+w/2+8,y+39*scale),(x+w/2,y+49*scale)],fill=color)
def draw_person(d,x,y,kind,pose=0,scale=1,alpha=255,rank_override=None):
 # Pose 0 idle, 1 guard, 2 lunge, 3 dodge, 4 kick, 5 hit/fall, 6 walk.
 # coordinates are local to the hip; limbs have rounded articulated joints.
 palette={
  "bruce":{"suit":(239,185,51),"trim":(24,28,34),"skin":(224,166,126),"hair":(18,18,21),"belt":(25,25,29)},
  "opponent":{"suit":(50,119,164),"trim":(25,35,53),"skin":(174,123,100),"hair":(29,25,25),"belt":(190,65,56)},
  "ally":{"suit":(104,190,154),"trim":(62,48,93),"skin":(225,174,145),"hair":(43,27,42),"belt":(174,118,232)}
 }[kind]
 suit,trim,skin,hair,belt=[tuple(v) for v in palette.values()]
 def P(px,py): return (int(x+px*scale),int(y+py*scale))
 # Joint sets shift with action. Pose values animate full-body attacks.
 shift={0:(0,0,0),1:(-4,-4,0),2:(28,-12,1),3:(-28,-5,-1),4:(30,-8,1),5:(-18,40,-1),6:(18,0,1)}.get(pose,(0,0,0))
 sx,sy,turn=shift
 # limbs
 if pose==3: legs=[(0,5),(-35,58),(-63,98),(28,58),(55,100)]; arms=[(-8,-55),(-60,-32),(-83,-45),(12,-52),(48,-85)]
 elif pose==4: legs=[(0,4),(-26,58),(-50,105),(25,48),(112,-8)]; arms=[(-5,-60),(-55,-26),(-78,-10),(12,-56),(70,-35)]
 elif pose==5: legs=[(0,5),(-22,55),(-60,85),(25,54),(62,88)]; arms=[(-5,-55),(-55,-18),(-80,2),(15,-50),(58,-20)]
 elif pose==2: legs=[(0,5),(-28,58),(-52,104),(22,50),(66,90)]; arms=[(-5,-58),(-55,-40),(-90,-45),(14,-55),(75,-65)]
 elif pose==6: legs=[(0,4),(-28,56),(-55,104),(22,53),(48,101)]; arms=[(-5,-58),(-36,-20),(-50,8),(12,-55),(38,-20)]
 else: legs=[(0,5),(-27,58),(-47,105),(24,58),(50,105)]; arms=[(-5,-58),(-42,-34),(-56,-4),(12,-55),(58,-30)]
 # torso silhouette
 hip=P(sx,0); neck=P(sx+2, -63+sy); shoulder=P(sx,-57+sy)
 torso=[P(sx-25,-58+sy),P(sx+23,-58+sy),P(sx+32,-7),P(sx+17,10),P(sx-20,10),P(sx-34,-8)]
 d.polygon(torso,fill=suit,outline=INK)
 d.line(torso+[torso[0]],fill=INK,width=max(2,int(5*scale)),joint="curve")
 # shirt seams / martial-arts sash
 d.line([P(sx-18,-49+sy),P(sx+18,-8)],fill=trim,width=max(2,int(4*scale)))
 d.line([P(sx+18,-49+sy),P(sx-16,-8)],fill=trim,width=max(2,int(3*scale)))
 d.rounded_rectangle((P(sx-25,-12)[0],P(sx-25,-12)[1],P(sx+25,-4)[0],P(sx+25,-4)[1]),radius=3,fill=belt,outline=INK,width=2)
 # legs with jointed knees
 for a,b,c in [(P(sx-12,5),P(sx-27+legs[1][0],58+legs[1][1]*.0),P(sx-47,105)),(P(sx+12,5),P(sx+24,58),P(sx+50+legs[4][0]*.15,105+legs[4][1]*.12))]:
  line(d,[a,b,c],trim,max(8,int(15*scale)))
  d.ellipse((b[0]-5*scale,b[1]-5*scale,b[0]+5*scale,b[1]+5*scale),fill=skin,outline=INK,width=2)
 # arms
 armsets=[(P(sx-25,-51+sy),P(sx-48+arms[1][0]*.2,-28+sy),P(sx-56+arms[2][0]*.12,-6+sy)),(P(sx+25,-51+sy),P(sx+arms[3][0]*.2+32,-28+sy),P(sx+arms[4][0]*.35+40,-8+sy))]
 for a,b,c in armsets:
  line(d,[a,b,c],skin,max(7,int(13*scale)))
  d.ellipse((c[0]-5*scale,c[1]-5*scale,c[0]+5*scale,c[1]+5*scale),fill=skin,outline=INK,width=2)
 # head and facial details
 hx,hy=P(sx+2,-91+sy)
 r=int(25*scale)
 d.ellipse((hx-r,hy-r,hx+r,hy+r),fill=skin,outline=INK,width=max(2,int(4*scale)))
 # hair cap and Bruce's distinctive short spiked silhouette
 d.pieslice((hx-r-2,hy-r-7,hx+r+2,hy+r),180,360,fill=hair,outline=INK,width=2)
 if kind=="bruce":
  for i in range(5):
   xx=hx-r+6+i*9
   d.polygon([(xx,hy-r+4),(xx+4,hy-r-10-(i%2)*4),(xx+9,hy-r+6)],fill=hair,outline=INK)
 elif kind=="ally":
  d.pieslice((hx-r-12,hy-r-5,hx+r+14,hy+r+26),170,350,fill=hair,outline=INK,width=2)
  d.line((hx-r-5,hy-2,hx-r-12,hy+33),fill=hair,width=max(3,int(7*scale)))
 # face
 d.ellipse((hx+4*scale,hy-2*scale,hx+9*scale,hy+4*scale),fill=INK)
 d.line((hx+4*scale,hy+12*scale,hx+13*scale,hy+10*scale),fill=INK,width=max(1,int(2*scale)))
 # boots
 for xx,yy,sgn in [(hx*0+P(sx-47,105)[0],P(sx-47,105)[1],-1),(P(sx+50,105)[0],P(sx+50,105)[1],1)]:
  d.rounded_rectangle((xx-12*scale,yy-3*scale,xx+18*scale,yy+11*scale),radius=int(5*scale),fill=trim,outline=INK,width=2)
 # rank above head
 rank=rank_override or {"bruce":"800 000 000","opponent":"5 000 000","ally":"4 000"}[kind]
 rank_plate(d,hx,hy-68*scale,rank,{"bruce":GOLD,"opponent":RED,"ally":PURPLE}[kind],max(.7,scale*.78))
def burst(d,x,y,t):
 for i in range(20):
  a=i*math.tau/20+t*.3
  r1=25+(i%3)*7; r2=80+(i%4)*18
  d.line((x+math.cos(a)*r1,y+math.sin(a)*r1,x+math.cos(a)*r2,y+math.sin(a)*r2),fill=GOLD,width=3)
 d.ellipse((x-28,y-28,x+28,y+28),fill=WHITE,outline=RED,width=6)
def panel(d,tagline,headline,sub=None,accent=GOLD):
 d.rounded_rectangle((18,18,240,54),radius=10,fill=accent,outline=INK,width=3)
 txt(d,tagline.upper(),(28,26),14,INK)
 txt(d,headline.upper(),(22,70),24,WHITE,2)
 if sub: txt(d,sub,(24,110),13,PAPER,1)
def frame(t,duration,job):
 im=arena(t); d=ImageDraw.Draw(im)
 # scene 1: the lowest-ranked challenger enters the arena
 if t<8:
  q=t/8
  panel(d,"LE TOURNOI DES 800 MILLIONS","LE DERNIER DU CLASSEMENT")
  x=ease(0,8,t)
  draw_person(d,140+int(70*smooth(q)),790,"bruce",6 if t>4 else 0,1.05)
  centered(d,"800 000 000e",520,36,GOLD)
  if t>3: centered(d,"TOUT EN BAS. PERSONNE NE PARIE SUR LUI.",575,14,WHITE)
 # scene 2: rival revealed and confrontation
 elif t<15:
  q=(t-8)/7
  panel(d,"PROCHAIN COMBAT","RANG 5 000 000")
  draw_person(d,145,790,"bruce",1,1.0)
  draw_person(d,405,790,"opponent",1,1.0)
  if t>10:
   d.polygon([(210,690),(330,690),(300,735),(240,735)],fill=RED,outline=INK)
   centered(d,"QUE LE COMBAT COMMENCE !",600,18,GOLD)
 # scene 3: choreographed exchange
 elif t<34:
  q=(t-15)/19
  panel(d,"DUEL POUR LA SURVIE","ESQUIVE. CONTRE. IMPACT.")
  # timed phases are smooth, not still-card changes
  if q<.24:
   p=smooth(q/.24); bx=int(mix(165,245,p)); ox=int(mix(390,330,p))
   draw_person(d,bx,790,"bruce",1,1.0); draw_person(d,ox,790,"opponent",2,1.0)
  elif q<.45:
   p=smooth((q-.24)/.21)
   draw_person(d,245,790,"bruce",3,1.0)
   draw_person(d,int(mix(330,275,p)),790,"opponent",2,1.0)
   for i in range(8):
    d.line((280+i*5,620,300+i*5,590),fill=CYAN,width=2)
  elif q<.7:
   p=smooth((q-.45)/.25)
   draw_person(d,int(mix(245,285,p)),790,"bruce",4,1.08)
   draw_person(d,275,790,"opponent",5,1.0)
   if q>.56: burst(d,320,660,t)
   centered(d,"WHAM !",570,44,GOLD)
  else:
   p=smooth((q-.7)/.3)
   draw_person(d,300,790,"bruce",1,1.0)
   draw_person(d,int(mix(275,420,p)),850,"opponent",5,1.0)
   centered(d,"VICTOIRE !",565,38,GOLD)
   rank_plate(d,270,500,"RANG EN HAUSSE",CYAN,1.0)
 # scene 4: a new challenger arrives
 elif t<45:
  q=(t-34)/11
  panel(d,"UNE RENCONTRE INATTENDUE","LA COMBATTANTE N° 4 000")
  draw_person(d,205,790,"bruce",0,1.0,rank_override="4 999 999")
  draw_person(d,int(mix(450,360,smooth(q))),790,"ally",6,1.0)
  if t>39:
   d.rounded_rectangle((205,560,490,625),radius=15,fill=PAPER,outline=INK,width=3)
   txt(d,"TON COURAGE M'IMPRESIONNE.",(220,580),13,INK)
 # scene 5: alliance and next threat
 else:
  q=(t-48)/(duration-48)
  panel(d,"ILS FONT ÉQUIPE","DEUX ALLIÉS. UN MÊME OBJECTIF.")
  draw_person(d,205,790,"bruce",1,1.0)
  draw_person(d,355,790,"ally",1,1.0)
  # towering ranking board and distant rank one
  d.rounded_rectangle((65,230,475,470),radius=18,fill=(13,18,29),outline=GOLD,width=5)
  centered(d,"CLASSEMENT MONDIAL",250,20,GOLD)
  centered(d,"1. ???",300,28,WHITE)
  centered(d,"4 000 000 000 ...",345,16,MUTED)
  centered(d,"LE SOMMET EST ENCORE LOIN.",405,14,RED)
  if t>53:
   for x in range(80,470,18):
    d.ellipse((x,520,x+5,525),fill=PURPLE)
   centered(d,"PROCHAINE ÉPREUVE : SURVIVRE À DEUX.",560,15,CYAN)
 # cinematic vignette and bottom captions safe zone
 overlay=Image.new("RGBA",(W,H),(0,0,0,0)); od=ImageDraw.Draw(overlay)
 od.rectangle((0,0,W,7),fill=GOLD); od.rectangle((0,H-9,W,H),fill=GOLD)
 im=Image.alpha_composite(im.convert("RGBA"),overlay).convert("RGB")
 return im
def srt_time(s):
 ms=int(s*1000); h=ms//3600000; ms%=3600000; m=ms//60000; ms%=60000; sec=ms//1000; ms%=1000
 return f"{h:02}:{m:02}:{sec:02},{ms:03}"
def main():
 ap=argparse.ArgumentParser(); ap.add_argument("--job-json",required=True); a=ap.parse_args()
 job=json.loads(a.job_json)
 title=job["title"]; duration=max(50,min(65,int(job.get("duration",60))))
 narration=job["script"]
 OUT.mkdir(parents=True,exist_ok=True)
 slug=re.sub(r"[^a-z0-9]+","-",title.lower()).strip("-")[:48]
 mp4=OUT/(slug+".mp4"); poster=OUT/(slug+".jpg"); meta=OUT/(slug+".json"); srt=OUT/(slug+".srt")
 beats=[
  ("Dans cette arène, chaque combattant porte son rang au-dessus de la tête. Bruce Lee commence au tout dernier rang : 800 000 000. Son premier adversaire est classé 5 000 000.",0,11),
  ("Il le provoque. Bruce accepte le duel. Le gong retentit : le combat commence. Les tribunes explosent de surprise.",11,19),
  ("L'adversaire fonce avec puissance. Bruce esquive le premier coup et observe son rythme. Il pivote, évite une nouvelle attaque, puis lance une contre-attaque précise. L'impact est décisif : son rival tombe. Le classement s'actualise. Bruce vient de gagner des places.",19,38),
  ("Une combattante s'avance. Son rang : 4 000. Elle respecte son sang-froid. Ils échangent quelques mots et décident de faire équipe.",38,48),
  ("Ensemble, ils regardent le classement mondial. Le rang numéro un semble inaccessible. Mais Bruce n'est plus seul. Leur prochaine épreuve commence maintenant.",48,duration)
 ]
 # Use a single French narrator for the entire story.
 with tempfile.TemporaryDirectory() as td:
  td=Path(td); wav=td/"narration.wav"; silent=td/"silent.mp4"; frames=td/"frames"; frames.mkdir()
  subprocess.run(["espeak-ng","-v","fr-fr+m3","-s","130","-p","38","-a","175","-w",str(wav),narration],check=True)
  probe=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","default=nw=1:nk=1",str(wav)],capture_output=True,text=True,check=True)
  audio_len=float(probe.stdout.strip())
  if not 50.0 <= audio_len <= 65.0:
   raise RuntimeError(f"Narration duration {audio_len:.1f}s is outside the 50–65s target; refusing a truncated or padded render.")
  duration=audio_len
  total=int(duration*FPS)
  for i in range(total):
   t=i/FPS
   im=frame(t,duration,job)
   im=im.resize((W*2,H*2),Image.Resampling.LANCZOS)
   im.save(frames/f"{i:05d}.jpg",quality=88)
   if i==0: im.resize((W*2,H*2)).save(poster,quality=94)
  subprocess.run(["ffmpeg","-y","-loglevel","error","-framerate",str(FPS),"-i",str(frames/"%05d.jpg"),"-i",str(wav),"-vf","scale=1080:1920,format=yuv420p","-c:v","libx264","-preset","veryfast","-crf","20","-c:a","aac","-b:a","160k","-shortest","-movflags","+faststart",str(mp4)],check=True)
 srt.write_text("\n\n".join(f"{i+1}\n{srt_time(start)} --> {srt_time(end)}\n{line}" for i,(line,start,end) in enumerate(beats))+"\n",encoding="utf-8")
 meta.write_text(json.dumps({"title":title,"style":"original-animated-comic","duration_seconds":duration,"resolution":"1080x1920","fps":FPS,"narrator":"single French male espeak-ng fr-fr+m3","characters":["Bruce-inspired martial artist","rank 5,000,000 rival","rank 4,000 female ally"],"assets":"all characters and backgrounds drawn procedurally for this original episode","fiction":True,"audio_duration_seconds":audio_len},ensure_ascii=False,indent=2),encoding="utf-8")
 print(json.dumps({"mp4":str(mp4),"poster":str(poster),"srt":str(srt),"duration":duration,"audio_duration":audio_len}))
if __name__=="__main__": main()
