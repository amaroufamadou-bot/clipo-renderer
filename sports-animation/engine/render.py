#!/usr/bin/env python3
"""High-motion comic-book sports renderer: articulated athlete, exercise choreography and kinetic panels."""
import argparse, json, math, re, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"output"
W,H,FPS=1080,1920,30
INK=(13,15,20); PAPER=(247,241,222); RED=(255,72,65); YELLOW=(255,220,58); WHITE=(255,255,248); MUTED=(166,166,157)
FONT="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

def font(size,bold=True):
    try: return ImageFont.truetype(FONT if bold else FONT_REG,size)
    except: return ImageFont.load_default()

def wrap(draw,text,f,max_width):
    lines=[]; line=""
    for word in str(text).split():
        test=(line+" "+word).strip()
        if draw.textbbox((0,0),test,font=f)[2] <= max_width: line=test
        else:
            if line: lines.append(line)
            line=word
    if line: lines.append(line)
    if line: lines.append(line)
    return lines

def lerp(a,b,t): return a+(b-a)*t
def smooth(t): return t*t*(3-2*t)
def ease(t): return 1-(1-t)*(1-t)

def polyline(d,pts,fill,width):
    d.line([(int(x),int(y)) for x,y in pts],fill=fill,width=width,joint="curve")
    r=max(3,width//2)
    for x,y in pts[1:-1]: d.ellipse((int(x-r),int(y-r),int(x+r),int(y+r)),fill=fill)

def halftone(d,box,spacing=24,rad=3,color=(105,92,74)):
    x0,y0,x1,y1=box
    for y in range(y0,y1,spacing):
        for x in range(x0,x1,spacing):
            d.ellipse((x-rad,y-rad,x+rad,y+rad),fill=color)

def speed_lines(d,cx,cy,phase,accent=YELLOW):
    for i in range(34):
        a=(i/34)*math.tau+phase*.10
        inner=180+(i%5)*24
        outer=780+(i%7)*42
        x1=cx+math.cos(a)*inner; y1=cy+math.sin(a)*inner
        x2=cx+math.cos(a)*outer; y2=cy+math.sin(a)*outer
        d.line((x1,y1,x2,y2),fill=accent,width=2 if i%3 else 5)

def comic_burst(d,cx,cy,r1,r2,points=18,fill=YELLOW):
    pts=[]
    for i in range(points*2):
        a=-math.pi/2+i*math.pi/points
        r=r1 if i%2==0 else r2
        pts.append((cx+math.cos(a)*r,cy+math.sin(a)*r))
    d.polygon(pts,fill=fill,outline=INK,width=8)

def background(frame,scene,phase):
    im=Image.new("RGB",(W,H),PAPER); d=ImageDraw.Draw(im)
    d.rectangle((0,0,W,220),fill=INK)
    d.rectangle((0,1440,W,H),fill=(28,29,34))
    # Gym wall panels, overhead strip lights and floor perspective.
    for x in range(-100,W+200,250):
        d.polygon([(x,230),(x+180,230),(x+110,1410),(x-40,1410)],fill=(233,225,203),outline=(207,197,173))
        d.line((x+40,300,x+5,1320),fill=(215,204,179),width=4)
    for x in range(80,W,260):
        d.rounded_rectangle((x,250,x+150,270),radius=8,fill=YELLOW)
    for i in range(10):
        y=1460+i*48
        d.line((0,y,W,y-130),fill=(68,69,72),width=3)
    # Dumbbell racks and gym silhouettes.
    d.rectangle((70,1060,270,1090),fill=INK)
    for x in (100,155,210):
        d.ellipse((x-20,1020,x+20,1060),fill=(86,89,93),outline=INK,width=5)
    halftone(d,(0,270,W,1410),30,2,(218,207,181))
    return im

def athlete_points(t):
    # Side-view deadlift key poses, interpolated continuously from floor to lockout.
    keys=[
      {"hip":(500,1120),"shoulder":(520,780),"knee":(430,1260),"ankle":(370,1400),"elbow":(610,1000),"wrist":(570,1190),"head":(540,690),"bar":(570,1310)},
      {"hip":(520,1060),"shoulder":(560,740),"knee":(455,1220),"ankle":(390,1400),"elbow":(645,940),"wrist":(595,1120),"head":(580,650),"bar":(595,1230)},
      {"hip":(560,940),"shoulder":(585,610),"knee":(500,1160),"ankle":(420,1400),"elbow":(665,820),"wrist":(620,1010),"head":(600,520),"bar":(620,1110)},
      {"hip":(570,840),"shoulder":(580,510),"knee":(520,1110),"ankle":(430,1400),"elbow":(650,700),"wrist":(620,910),"head":(595,420),"bar":(620,1010)},
      {"hip":(570,820),"shoulder":(580,490),"knee":(520,1100),"ankle":(430,1400),"elbow":(650,680),"wrist":(620,890),"head":(595,400),"bar":(620,990)}
    ]
    n=len(keys)-1; p=max(0,min(.9999,t))*n; i=int(p); u=smooth(p-i)
    return {k:(lerp(keys[i][k][0],keys[i+1][k][0],u),lerp(keys[i][k][1],keys[i+1][k][1],u)) for k in keys[i]}

def draw_barbell(d,x,y,energy=0):
    x=int(x); y=int(y); d.line((x-320,y,x+320,y),fill=INK,width=24)
    d.line((x-300,y-5,x+300,y-5),fill=(95,98,104),width=7)
    for side in (-1,1):
        cx=x+side*245
        for r in (82,64,46):
            d.ellipse((cx-r,y-r,cx+r,y+r),fill=(35,38,44),outline=(177,181,183),width=8)
        d.ellipse((cx-13,y-13,cx+13,y+13),fill=YELLOW,outline=INK,width=4)
    if energy>.1:
        for i in range(7):
            yy=y+40+i*12
            d.line((x-210,yy,x+210,yy),fill=(255,72,65,180),width=2)

def draw_athlete(d,p,phase,accent=RED):
    hip=p["hip"]; shoulder=p["shoulder"]; knee=p["knee"]; ankle=p["ankle"]
    elbow=p["elbow"]; wrist=p["wrist"]; head=p["head"]
    # Ground shadow and feet contact.
    d.ellipse((270,1390,610,1460),fill=(0,0,0))
    # Legs with visible joint anatomy and dark shorts.
    polyline(d,[hip,(hip[0]-35,hip[1]+100),knee,ankle],INK,66)
    polyline(d,[hip,(hip[0]-35,hip[1]+100),knee,ankle],(55,61,72),42)
    polyline(d,[hip,(hip[0]+45,hip[1]+110),(knee[0]+85,knee[1]+20),(ankle[0]+90,ankle[1])],INK,62)
    polyline(d,[hip,(hip[0]+45,hip[1]+110),(knee[0]+85,knee[1]+20),(ankle[0]+90,ankle[1])],(65,69,78),38)
    # Shoes firmly planted.
    d.rounded_rectangle((ankle[0]-65,ankle[1]-10,ankle[0]+55,ankle[1]+50),radius=18,fill=WHITE,outline=INK,width=10)
    d.rounded_rectangle((ankle[0]+25,ankle[1]-8,ankle[0]+140,ankle[1]+48),radius=18,fill=WHITE,outline=INK,width=10)
    # Torso, trapezius, back and shoulders.
    polyline(d,[hip,(hip[0]-15,(hip[1]+shoulder[1])*.52),shoulder],INK,145)
    polyline(d,[hip,(hip[0]-15,(hip[1]+shoulder[1])*.52),shoulder],(44,52,65),112)
    # Highlighted comic muscle planes.
    d.arc((shoulder[0]-95,shoulder[1]-90,shoulder[0]+110,shoulder[1]+145),185,345,fill=(245,178,132),width=18)
    # Arm reaches to the bar with wrist grip; both sides layered.
    polyline(d,[shoulder,elbow,wrist],INK,48)
    polyline(d,[shoulder,elbow,wrist],(191,112,83),30)
    polyline(d,[(shoulder[0]-35,shoulder[1]+20),(elbow[0]-20,elbow[1]),(wrist[0]-10,wrist[1])],(235,166,125),10)
    polyline(d,[(shoulder[0]+110,shoulder[1]+40),(elbow[0]+115,elbow[1]+10),(wrist[0]+115,wrist[1])],INK,44)
    polyline(d,[(shoulder[0]+110,shoulder[1]+40),(elbow[0]+115,elbow[1]+10),(wrist[0]+115,wrist[1])],(191,112,83),28)
    # Neck and head.
    d.rounded_rectangle((head[0]-34,head[1]+40,head[0]+42,head[1]+125),radius=20,fill=(184,108,83),outline=INK,width=8)
    d.ellipse((head[0]-78,head[1]-86,head[0]+78,head[1]+78),fill=(211,139,105),outline=INK,width=10)
    d.pieslice((head[0]-83,head[1]-100,head[0]+82,head[1]+30),180,360,fill=(28,25,26))
    d.ellipse((head[0]+18,head[1]-5,head[0]+32,head[1]+9),fill=INK)
    d.line((head[0]+5,head[1]+35,head[0]+42,head[1]+38),fill=(90,42,39),width=7)
    # Tank top with contrasting shoulder straps.
    d.polygon([(shoulder[0]-75,shoulder[1]+25),(shoulder[0]+72,shoulder[1]+25),(hip[0]+90,hip[1]-10),(hip[0]-80,hip[1]-10)],fill=(30,35,48),outline=INK)
    d.line((shoulder[0]-45,shoulder[1]+25,shoulder[0]-15,shoulder[1]+115),fill=accent,width=15)
    d.line((shoulder[0]+40,shoulder[1]+25,shoulder[0]+15,shoulder[1]+115),fill=accent,width=15)

def panel_text(d,kicker,headline,sub,accent=YELLOW):
    d.rounded_rectangle((48,52,520,116),radius=18,fill=accent,outline=INK,width=7)
    d.text((72,66),kicker.upper(),font=font(30),fill=INK)
    lines=wrap(d,headline.upper(),font(66),920)
    y=160
    for line in lines[:2]:
        d.text((54,y),line,font=font(66),fill=WHITE,stroke_width=5,stroke_fill=INK); y+=78
    d.rounded_rectangle((48,1640,1032,1840),radius=24,fill=INK,outline=accent,width=8)
    for i,line in enumerate(wrap(d,sub,font(34,False),900)[:3]):
        d.text((82,1680+i*48),line,font=font(34,False),fill=WHITE)

def render_frame(job,scene,local_t,frame_idx,total_frames):
    title=job["title"]; sport=job["sport"]
    im=background(frame_idx,scene,local_t); d=ImageDraw.Draw(im)
    p=athlete_points(local_t)
    # Cinematic comic camera drift and slight simulated handheld energy.
    shift=int(math.sin(local_t*math.pi*2)*12)
    d2=ImageDraw.Draw(im)
    # Impact rays intensify through the concentric lift.
    if .34<local_t<.92: speed_lines(d2,590,950,local_t,RED if scene%2 else YELLOW)
    draw_athlete(d2,p,local_t,RED if scene%2 else YELLOW)
    draw_barbell(d2,p["bar"][0],p["bar"][1],max(0,(local_t-.25)*1.5))
    # Motion echoes on the bar during acceleration.
    if .25<local_t<.75:
        for k in range(1,4):
            y=int(p["bar"][1]+k*20)
            d2.line((p["bar"][0]-280,y,p["bar"][0]+280,y),fill=(255,72,65),width=max(1,6-k))
    if local_t>.82:
        comic_burst(d2,840,740,75,155,16,YELLOW)
        d2.text((740,690),"BOOM!",font=font(54),fill=INK,stroke_width=3,stroke_fill=WHITE)
    beats=[
      ("TECHNIQUE","POSITION DE DÉPART","Dos gainé. Pieds ancrés. Barre proche des tibias."),
      ("TENSION","CRÉE LA TENSION","Prends la barre, verrouille le tronc et pousse le sol."),
      ("PUISSANCE","LA BARRE MONTE","Hanches et épaules montent ensemble. Garde la barre près du corps."),
      ("CONTRÔLE","VERROUILLE EN HAUT","Grandis-toi sans cambrer. Stabilise le mouvement."),
      ("MAÎTRISE","REDESCENDS CONTRÔLÉ","Replace les hanches puis les genoux. Chaque répétition compte.")
    ]
    kicker,headline,sub=beats[min(scene,len(beats)-1)]
    panel_text(d2,kicker,headline,sub,YELLOW if scene%2==0 else RED)
    # Issue number and progress meter.
    d2.text((850,68),f"#{scene+1:02d}",font=font(34),fill=WHITE)
    d2.rectangle((48,1880,1032,1896),fill=(75,75,75))
    d2.rectangle((48,1880,48+int(984*(frame_idx+1)/total_frames),1896),fill=RED)
    return im

def probe(path):
    raw=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration:stream=codec_name,width,height,r_frame_rate,codec_type","-of","json",str(path)],capture_output=True,text=True,check=True)
    return json.loads(raw.stdout)

def srt_time(seconds):
    ms=round(seconds*1000); h=ms//3600000; ms%=3600000; m=ms//60000; ms%=60000; s=ms//1000; ms%=1000
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--job-json",required=True); a=ap.parse_args()
    job=json.loads(a.job_json)
    title=str(job.get("title","Force en mouvement"))[:80]; script=str(job.get("script",""))[:3000]
    sport=str(job.get("sport","Musculation"))[:40]; duration=max(15,min(60,int(job.get("duration",24))))
    ratio=job.get("format","9:16"); size={"9:16":(W,H),"16:9":(1920,1080),"1:1":(1080,1080)}.get(ratio,(W,H))
    if size!=(W,H): raise ValueError("This premium comic choreography is currently mastered for vertical 9:16 output.")
    captions=job.get("captions",True) is not False
    # Exercise choreography is deliberately divided into five distinct visual beats.
    beats=[x.strip() for x in re.split(r"(?<=[.!?])\s+|\n+",script) if x.strip()]
    if not beats: beats=["Une répétition maîtrisée commence par une bonne position."]
    count=5; beats=(beats*count)[:count]
    OUT.mkdir(exist_ok=True); slug=re.sub(r"[^a-z0-9]+","-",title.lower()).strip("-")[:48] or "sports-comics"
    mp4=OUT/(slug+".mp4"); poster=OUT/(slug+".jpg"); meta=OUT/(slug+".json"); srt=OUT/(slug+".srt")
    total_frames=duration*FPS; frames_per=total_frames//count; remainder=total_frames%count
    poster_im=render_frame(job,0,.18,0,total_frames); poster_im.save(poster,quality=92)
    srt.write_text("\n\n".join(f"{i+1}\n{srt_time(i*duration/count)} --> {srt_time((i+1)*duration/count)}\n{beat}" for i,beat in enumerate(beats))+"\n",encoding="utf-8")
    with tempfile.TemporaryDirectory() as td:
        wavs=[]
        narration=" ".join(beats)
        wav=Path(td)/"voice.wav"
        subprocess.run(["espeak-ng","-v","fr-fr","-s","148","-p","39","-w",str(wav),narration],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        concat=Path(td)/"audio.txt"
        concat.write_text(f"file '{wav.as_posix()}'\n",encoding="utf-8")
        raw=subprocess.Popen(["ffmpeg","-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-","-an","-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p","-movflags","+faststart",str(mp4)],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        frame_idx=0
        try:
            for scene in range(count):
                n=frames_per+(1 if scene<remainder else 0)
                for k in range(n):
                    t=k/max(1,n-1)
                    img=render_frame(job,scene,t,frame_idx,total_frames)
                    raw.stdin.write(img.tobytes()); frame_idx+=1
        finally:
            raw.stdin.close()
        err=raw.stderr.read().decode("utf-8","ignore"); code=raw.wait()
        if code: raise RuntimeError("FFmpeg video encode failed: "+err[-1500:])
        tmp=Path(td)/"final.mp4"
        cmd=["ffmpeg","-loglevel","error","-y","-i",str(mp4),"-i",str(wav)]
        if captions: cmd+=["-i",str(srt)]
        cmd+=["-map","0:v:0","-map","1:a:0"]
        if captions: cmd+=["-map","2:s:0","-c:s","mov_text"]
        cmd+=["-c:v","copy","-c:a","aac","-b:a","160k","-af","loudnorm=I=-16:TP=-1.5:LRA=11","-shortest","-movflags","+faststart",str(tmp)]
        subprocess.run(cmd,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); tmp.replace(mp4)
    report=probe(mp4); streams=report.get("streams",[])
    if not any(s.get("codec_name")=="h264" for s in streams): raise RuntimeError("H.264 validation failed")
    if not any(s.get("codec_name")=="aac" for s in streams): raise RuntimeError("AAC validation failed")
    video=next(s for s in streams if s.get("codec_type")=="video")
    if video.get("width")!=W or video.get("height")!=H: raise RuntimeError("1080x1920 validation failed")
    if captions and not any(s.get("codec_type")=="subtitle" for s in streams): raise RuntimeError("Subtitle validation failed")
    data={"title":title,"sport":sport,"format":ratio,"duration_seconds":report["format"]["duration"],"fps":FPS,"resolution":"1080x1920","style":"high-motion-comics","captions":captions,"created_at":__import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),"video":mp4.name,"poster":poster.name,"subtitles":srt.name if captions else None,"validation":"passed"}
    meta.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(data,ensure_ascii=False))
if __name__=="__main__": main()
