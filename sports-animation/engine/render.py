#!/usr/bin/env python3
"""Deterministic comic-panel sports renderer. No paid generative-video API required."""
import argparse, json, re, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
INK=(16,16,20); PAPER=(246,239,220); LIME=(216,255,62); RED=(255,83,70); WHITE=(255,255,250)
FONTS=["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf","/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]

def font(size,bold=True):
    try: return ImageFont.truetype(FONTS[0 if bold else 1],size)
    except: return ImageFont.load_default()

def wrap(draw,text,f,max_width):
    words=str(text).split(); lines=[]; line=""
    for word in words:
        test=(line+" "+word).strip()
        if draw.textbbox((0,0),test,font=f)[2] <= max_width: line=test
        else:
            if line: lines.append(line)
            line=word
    if line: lines.append(line)
    return lines

def athlete(draw,w,h,accent):
    # Abstract original athlete silhouette; never based on a real person.
    cx=int(w*.72); cy=int(h*.58); scale=min(w,h)*.001
    head=int(42*scale*2.2)
    draw.ellipse((cx-head,cy-int(260*scale),cx+head,cy-int(260*scale)+head*2),fill=PAPER,outline=INK,width=8)
    draw.line([(cx,cy-int(180*scale)),(cx-int(15*scale),cy+int(35*scale))],fill=INK,width=max(2,int(34*scale)))
    draw.line([(cx-int(5*scale),cy-int(130*scale)),(cx-int(125*scale),cy-int(55*scale)),(cx-int(180*scale),cy-int(125*scale))],fill=INK,width=max(2,int(25*scale)))
    draw.line([(cx-int(5*scale),cy-int(130*scale)),(cx+int(125*scale),cy-int(205*scale))],fill=INK,width=max(2,int(25*scale)))
    draw.line([(cx-int(15*scale),cy+int(35*scale)),(cx-int(130*scale),cy+int(200*scale)),(cx-int(230*scale),cy+int(220*scale))],fill=accent,width=max(2,int(32*scale)))
    draw.line([(cx-int(15*scale),cy+int(35*scale)),(cx+int(120*scale),cy+int(160*scale)),(cx+int(220*scale),cy+int(110*scale))],fill=INK,width=max(2,int(32*scale)))

def make_panel(title,body,sport,index,size):
    w,h=size; im=Image.new("RGB",size,INK); d=ImageDraw.Draw(im)
    d.polygon([(0,0),(w,0),(int(w*.82),h),(0,h)],fill=(36,34,32))
    for y in range(20,h,34):
        for x in range(15,w,34):
            if (x+y+index*17)%3==0: d.ellipse((x,y,x+4,y+4),fill=(83,78,67))
    d.line([(0,int(h*.16)),(w,int(h*.02))],fill=LIME,width=max(3,w//90))
    d.text((int(w*.07),int(h*.07)),f"{sport.upper()}  /  PANEL {index+1:02d}",font=font(max(22,w//35)),fill=LIME)
    athlete(d,w,h,RED if index%2 else LIME)
    d.polygon([(int(w*.04),int(h*.57)),(int(w*.67),int(h*.57)),(int(w*.61),int(h*.83)),(int(w*.04),int(h*.83))],fill=PAPER,outline=INK)
    f=font(max(28,w//19)); lines=wrap(d,title.upper(),f,int(w*.56)); yy=int(h*.60)
    for line in lines[:3]:
        d.text((int(w*.075),yy),line,font=f,fill=INK); yy+=f.size+8
    bf=font(max(18,w//43),False); bl=wrap(d,body,bf,int(w*.82)); yy=int(h*.88)
    d.rectangle((int(w*.035),yy-12,int(w*.965),h-24),fill=(17,17,21),outline=LIME,width=3)
    for line in bl[:2]:
        d.text((int(w*.06),yy),line,font=bf,fill=WHITE); yy+=bf.size+6
    d.text((int(w*.86),int(h*.035)),"WF",font=font(max(22,w//30)),fill=WHITE)
    return im

def probe(path):
    p=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration:stream=codec_name,width,height,r_frame_rate,codec_type","-of","json",str(path)],capture_output=True,text=True,check=True)
    data=json.loads(p.stdout)
    return {"duration_seconds":round(float(data.get("format",{}).get("duration",0)),2),"streams":data.get("streams",[])}

def srt_time(seconds):
    ms=round(seconds*1000); hh=ms//3600000; ms%=3600000; mm=ms//60000; ms%=60000; ss=ms//1000; ms%=1000
    return f"{hh:02}:{mm:02}:{ss:02},{ms:03}"

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--job-json",required=True); a=ap.parse_args()
    job=json.loads(a.job_json)
    title=str(job.get("title","Sports story"))[:80]; script=str(job.get("script",""))[:1800]
    sport=str(job.get("sport","Sport"))[:30]; duration=max(15,min(60,int(job.get("duration",15))))
    ratio=job.get("format","9:16"); size={"9:16":(1080,1920),"16:9":(1920,1080),"1:1":(1080,1080)}.get(ratio,(720,1280))
    captions=job.get("captions",True) is not False
    beats=[x.strip() for x in re.split(r"(?<=[.!?])\s+|\n+",script) if x.strip()]
    if not beats: beats=[script or "Une histoire sportive commence ici."]
    count=max(3,min(6,len(beats),duration//3)); beats=(beats*count)[:count]
    OUT.mkdir(exist_ok=True); slug=re.sub(r"[^a-z0-9]+","-",title.lower()).strip("-")[:48] or "sports-video"
    mp4=OUT/(slug+".mp4"); poster=OUT/(slug+".jpg"); meta=OUT/(slug+".json"); srt=OUT/(slug+".srt")
    fps=24; per_scene=duration/count; frames_per=max(1,int(per_scene*fps))
    images=[make_panel(title if i==0 else f"{sport} : étape {i+1}",beat,sport,i,size) for i,beat in enumerate(beats)]
    images[0].save(poster,quality=88)
    srt.write_text("\n\n".join(f"{i+1}\n{srt_time(i*per_scene)} --> {srt_time((i+1)*per_scene)}\n{beat}" for i,beat in enumerate(beats))+"\n",encoding="utf-8")
    with tempfile.TemporaryDirectory() as td:
        wavs=[]
        for i,beat in enumerate(beats):
            wav=Path(td)/f"voice-{i:02d}.wav"; wavs.append(wav)
            cmd=["espeak-ng","-v","en-us" if job.get("language")=="en" else "fr-fr","-s","145","-w",str(wav),beat]
            subprocess.run(cmd,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        concat=Path(td)/"audio.txt"
        concat.write_text("".join(f"file '{p.as_posix()}'\n" for p in wavs),encoding="utf-8")
        raw=subprocess.Popen(["ffmpeg","-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{size[0]}x{size[1]}","-r",str(fps),"-i","-","-an","-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p","-movflags","+faststart",str(mp4)],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        try:
            for img in images:
                for frame in range(frames_per):
                    zoom=1.0+0.035*frame/max(1,frames_per-1)
                    nw,nh=int(size[0]*zoom),int(size[1]*zoom)
                    scaled=img.resize((nw,nh),Image.Resampling.LANCZOS)
                    ox=(nw-size[0])//2; oy=(nh-size[1])//2
                    raw.stdin.write(scaled.crop((ox,oy,ox+size[0],oy+size[1])).tobytes())
        finally:
            raw.stdin.close()
        err=raw.stderr.read().decode("utf-8","ignore"); code=raw.wait()
        if code: raise RuntimeError("FFmpeg video encode failed: "+err[-1200:])
        tmp=Path(td)/"final.mp4"
        cmd=["ffmpeg","-loglevel","error","-y","-i",str(mp4),"-f","concat","-safe","0","-i",str(concat)]
        if captions: cmd += ["-i",str(srt)]
        cmd += ["-map","0:v:0","-map","1:a:0"]
        if captions: cmd += ["-map","2:s:0","-c:s","mov_text"]
        cmd += ["-c:v","copy","-c:a","aac","-b:a","128k","-af","apad","-shortest","-movflags","+faststart",str(tmp)]
        subprocess.run(cmd,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        tmp.replace(mp4)
    report=probe(mp4)
    if not any(s.get("codec_name")=="h264" for s in report["streams"]): raise RuntimeError("H.264 validation failed")
    if not any(s.get("codec_name")=="aac" for s in report["streams"]): raise RuntimeError("AAC validation failed")
    if captions and not any(s.get("codec_type")=="subtitle" for s in report["streams"]): raise RuntimeError("Subtitle validation failed")
    data={"title":title,"sport":sport,"format":ratio,"duration_seconds":report["duration_seconds"],"style":"comics","captions":captions,"created_at":__import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),"video":mp4.name,"poster":poster.name,"subtitles":srt.name if captions else None,"validation":"passed"}
    meta.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(data,ensure_ascii=False))
if __name__=="__main__": main()
