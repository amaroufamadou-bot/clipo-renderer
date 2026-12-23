#!/usr/bin/env python3
"""Wealth Factory Studio: kinetic editorial cards and chapter-driven documentary render."""
from __future__ import annotations
import argparse, json, math, subprocess, tempfile, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

def run(cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode:
        raise RuntimeError(f"Command failed: {' '.join(map(str, cmd))}\n{p.stderr[-3000:]}")
    return p

def get_font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for p in candidates:
        if Path(p).exists(): return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def wrap(draw, text, font, max_width):
    words, lines, line = text.split(), [], ""
    for word in words:
        trial = (line + " " + word).strip()
        if draw.textbbox((0, 0), trial, font=font)[2] <= max_width: line = trial
        else:
            if line: lines.append(line)
            line = word
    if line: lines.append(line)
    return lines

def gradient(w, h):
    im = Image.new("RGB", (w, h)); px = im.load()
    for y in range(h):
        t = y / max(1, h - 1); c = (int(7+7*t), int(12+10*t), int(25+20*t))
        for x in range(w): px[x, y] = c
    return im

def draw_texture(draw, w, h, seed=0):
    for i in range(8):
        x = int((i*317+seed*97) % w); y = int((i*193+seed*61) % h); r = 90+(i%3)*55
        draw.ellipse((x-r,y-r,x+r,y+r), outline=(22,38,61), width=3)
    draw.polygon([(int(w*.72),0),(w,0),(w,int(h*.58))], fill=(15,27,46))

def make_card(path, project, chapter, text, index, total, kind, w=1920, h=1080):
    im=gradient(w,h); d=ImageDraw.Draw(im); draw_texture(d,w,h,index)
    margin=int(w*.075); accent=(255,177,62); white=(246,248,252); muted=(171,185,204)
    d.rounded_rectangle((margin,int(h*.105),margin+12,int(h*.19)),radius=6,fill=accent)
    d.text((margin+34,int(h*.115)),"WEALTH FACTORY  /  DOCUMENTAIRE",font=get_font(int(w*.018),True),fill=accent)
    if kind=="chapter":
        d.text((margin,int(h*.27)),"CHAPITRE",font=get_font(int(w*.028),True),fill=muted)
        d.text((margin,int(h*.34)),f"{chapter.get('number',1):02d}",font=get_font(int(w*.17),True),fill=accent)
        title=chapter.get("title","NOUVELLE PARTIE").upper()
        y=int(h*.58)
        for line in wrap(d,title,get_font(int(w*.066),True),int(w*.78))[:2]:
            d.text((margin,y),line,font=get_font(int(w*.066),True),fill=white,stroke_width=1,stroke_fill=(5,9,18)); y+=int(h*.075)
        d.text((margin,int(h*.83)),project.upper(),font=get_font(int(w*.018),True),fill=muted)
    else:
        d.text((margin,int(h*.25),),chapter.get("title","ANALYSE").upper()[:58],font=get_font(int(w*.022),True),fill=accent)
        d.text((margin,int(h*.34)),f"{index:02d}",font=get_font(int(w*.105),True),fill=(43,60,83))
        y=int(h*.43)
        for line in wrap(d,text,get_font(int(w*.038),True),int(w*.77))[:6]:
            d.text((margin,y),line,font=get_font(int(w*.038),True),fill=white); y+=int(h*.055)
        d.text((margin,int(h*.84)),f"{index:02d} / {total:02d}",font=get_font(int(w*.017),True),fill=muted)
    d.rounded_rectangle((margin,h-int(h*.075),w-margin,h-int(h*.068)),radius=4,fill=(38,51,70))
    d.rounded_rectangle((margin,h-int(h*.075),margin+int((w-2*margin)*index/max(total,1)),h-int(h*.068)),radius=4,fill=accent)
    im.save(path)

def wav_duration(path):
    with wave.open(str(path),"rb") as f: return f.getnframes()/f.getframerate()

def stamp(t):
    ms=max(0,int(t*1000)); hh,ms=divmod(ms,3600000); mm,ms=divmod(ms,60000); ss,ms=divmod(ms,1000)
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--project",required=True); args=ap.parse_args()
    cfg=json.loads(Path(args.project).read_text(encoding="utf-8"))
    out=Path(cfg.get("output_dir","wealth-factory-output")); out.mkdir(parents=True,exist_ok=True)
    w,h,fps=int(cfg.get("width",1920)),int(cfg.get("height",1080)),int(cfg.get("fps",25))
    scenes=cfg["scenes"]
    if not scenes: raise SystemExit("No scenes supplied.")
    tmp=Path(tempfile.mkdtemp(prefix="wf-studio-")); clips=[]; subtitles=[]; elapsed=0.0
    for scene_no,scene in enumerate(scenes):
        image=tmp/f"scene_{scene_no:04d}.png"; duration=float(scene["duration"])
        make_card(image,cfg.get("title","Wealth Factory"),scene.get("chapter",{}),scene.get("text",""),scene_no+1,len(scenes),"chapter" if scene.get("kind")=="chapter" else "body",w,h)
        clip=tmp/f"clip_{scene_no:04d}.mp4"; step="0.0010" if scene.get("kind")=="chapter" else "0.00045"
        vf=f"zoompan=z='min(zoom+{step},1.08)':d=1:s={w}x{h}:fps={fps},format=yuv420p"
        run(["ffmpeg","-y","-loglevel","error","-loop","1","-i",str(image),"-t",f"{duration:.3f}","-vf",vf,"-an","-c:v","libx264","-preset","ultrafast","-crf","25","-pix_fmt","yuv420p",str(clip)])
        clips.append(clip)
        if scene.get("kind")=="body": subtitles.append((elapsed,elapsed+duration,scene.get("text","")))
        elapsed+=duration
    concat=tmp/"clips.txt"; concat.write_text("".join(f"file '{p.as_posix()}'\n" for p in clips),encoding="utf-8")
    silent=tmp/"picture.mp4"
    run(["ffmpeg","-y","-loglevel","error","-f","concat","-safe","0","-i",str(concat),"-c","copy","-an",str(silent)])
    audio=Path(cfg["audio"]); final=out/"wealth_factory_documentary.mp4"
    run(["ffmpeg","-y","-loglevel","error","-i",str(silent),"-i",str(audio),"-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-b:a","192k","-ar","48000","-shortest","-movflags","+faststart",str(final)])
    srt=out/"wealth_factory_documentary.srt"
    with srt.open("w",encoding="utf-8") as f:
        for i,(start,end,text) in enumerate(subtitles,1): f.write(f"{i}\n{stamp(start)} --> {stamp(end)}\n{text}\n\n")
    report={"video":str(final),"duration_seconds":round(wav_duration(audio),2),"visual_scene_count":len(scenes),"resolution":f"{w}x{h}","fps":fps,"subtitle_mode":"scene-level estimated timing","audio_source":"Qwen3-TTS cloned voice","auto_publish":False}
    (out/"qa.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=="__main__": main()
