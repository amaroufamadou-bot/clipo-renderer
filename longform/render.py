#!/usr/bin/env python3
"""Wealth Factory Economy long-form renderer (first executable MVP)."""
from __future__ import annotations
import argparse, csv, json, math, re, shutil, subprocess, tempfile, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]

def run(cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode:
        raise RuntimeError(f"Command failed: {' '.join(map(str, cmd))}\n{p.stderr[-4000:]}")
    return p

def font(size, bold=False):
    candidates = (["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"] if bold else
                  ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"])
    for f in candidates:
        if Path(f).exists(): return ImageFont.truetype(f, size)
    return ImageFont.load_default()

def wrap(draw, text, fnt, max_width):
    words, lines, line = text.split(), [], ""
    for word in words:
        test = (line + " " + word).strip()
        if draw.textbbox((0,0), test, font=fnt)[2] <= max_width: line = test
        else:
            if line: lines.append(line)
            line = word
    if line: lines.append(line)
    return lines

def paragraphs(md):
    chunks = re.split(r"\n\s*\n", md.strip())
    out=[]
    for c in chunks:
        c=c.strip()
        if not c: continue
        if c.startswith("#"):
            continue
        c=re.sub(r"^[-*+]\s+", "", c, flags=re.M)
        c=re.sub(r"[*_\x60]", "", c)
        if c: out.append(c)
    return out

def make_frame(path, title, body, index, total, width, height):
    # Build a cheap vertical gradient and scale it; avoid per-pixel Python loops.
    strip=Image.new("RGB",(1,height))
    strip.putdata([(int(9+9*y/max(1,height-1)),int(16+10*y/max(1,height-1)),int(31+22*y/max(1,height-1))) for y in range(height)])
    im=strip.resize((width,height))
    d=ImageDraw.Draw(im)
    margin=int(width*.09)
    d.rounded_rectangle((margin,int(height*.12),margin+10,int(height*.19)),radius=5,fill=(245,177,66))
    d.text((margin+30,int(height*.115)),"WEALTH FACTORY  /  ÉCONOMIE",font=font(int(width*.018),True),fill=(245,177,66))
    d.text((margin,int(height*.24)),title[:100],font=font(int(width*.042),True),fill=(248,249,252))
    lines=wrap(d,body,font(int(width*.029)),int(width*.78))
    y=int(height*.39); line_h=int(height*.052)
    for line in lines[:7]:
        d.text((margin,y),line,font=font(int(width*.029)),fill=(215,224,237)); y+=line_h
    d.rounded_rectangle((margin,height-int(height*.13),width-margin,height-int(height*.125)),radius=3,fill=(49,64,86))
    d.rounded_rectangle((margin,height-int(height*.13),margin+int((width-2*margin)*index/max(total,1)),height-int(height*.125)),radius=3,fill=(245,177,66))
    d.text((margin,height-int(height*.105)),f"DOCUMENTAIRE  •  {index:02d}/{total:02d}",font=font(int(width*.014),True),fill=(148,165,188))
    im.save(path,quality=92)

def duration(path):
    with wave.open(str(path),"rb") as w: return w.getnframes()/float(w.getframerate())

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--project",required=True)
    args=ap.parse_args()
    cfg_path=Path(args.project).resolve()
    cfg=json.loads(cfg_path.read_text(encoding="utf-8"))
    base=cfg_path.parent
    script_path=(ROOT/cfg["script"]).resolve()
    text=script_path.read_text(encoding="utf-8")
    blocks=paragraphs(text)
    if not blocks: raise SystemExit("No narrative paragraphs found in script.")
    out=Path(cfg.get("output_dir","longform-output")).resolve(); out.mkdir(parents=True,exist_ok=True)
    width,height,fps=int(cfg.get("width",1920)),int(cfg.get("height",1080)),int(cfg.get("fps",25))
    if width%2 or height%2: raise SystemExit("Video dimensions must be even.")
    audio_path=(ROOT/cfg.get("narration","")).resolve() if cfg.get("narration") else None
    with tempfile.TemporaryDirectory() as td:
        td=Path(td); wav=td/"narration.wav"
        if audio_path and audio_path.exists():
            shutil.copy2(audio_path,wav)
            narration_source="user_recording"
        else:
            if not shutil.which("espeak-ng"): raise SystemExit("No narration.wav found and espeak-ng is unavailable.")
            ssml=" ".join(blocks)
            run(["espeak-ng","-v","fr-fr","-s",str(cfg.get("voice",{}).get("speed",145)),"-w",str(wav),ssml])
            narration_source="temporary_espeak_ng"
        total_audio=duration(wav)
        weights=[max(1,len(re.findall(r"\w+",p))) for p in blocks]
        weight_sum=sum(weights); scenes=[]; elapsed=0.0
        title=cfg.get("title","Wealth Factory")
        for i,(p,wgt) in enumerate(zip(blocks,weights),1):
            seg=total_audio*wgt/weight_sum
            frame=td/f"scene_{i:04d}.png"
            make_frame(frame,title,p,i,len(blocks),width,height)
            scenes.append((frame,seg,p,elapsed,elapsed+seg)); elapsed+=seg
        concat=td/"concat.txt"
        with concat.open("w",encoding="utf-8") as f:
            for frame,seg,*_ in scenes:
                f.write(f"file '{frame.as_posix()}'\nduration {seg:.6f}\n")
            f.write(f"file '{scenes[-1][0].as_posix()}'\n")
        silent=td/"silent.mp4"
        run(["ffmpeg","-y","-f","concat","-safe","0","-i",str(concat),"-r",str(fps),"-vf",f"scale={width}:{height},format=yuv420p","-c:v","libx264","-preset","veryfast","-crf","23","-an",str(silent)])
        mp4=out/"documentary.mp4"
        run(["ffmpeg","-y","-i",str(silent),"-i",str(wav),"-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-b:a","192k","-ar","48000","-shortest","-movflags","+faststart",str(mp4)])
        srt=out/"documentary.srt"
        def stamp(t):
            ms=int(t*1000); h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000)
            return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
        with srt.open("w",encoding="utf-8") as f:
            for i,(_,_,p,start,end) in enumerate(scenes,1):
                f.write(f"{i}\n{stamp(start)} --> {stamp(end)}\n{p}\n\n")
        with (out/"credits.csv").open("w",newline="",encoding="utf-8") as f:
            w=csv.writer(f); w.writerow(["asset","source","license","notes"])
            w.writerow(["generated editorial cards","original local rendering","original","No external media used in MVP"])
            if narration_source=="user_recording": w.writerow(["narration.wav","user supplied","user supplied","Recorded voice master"])
        report={"title":title,"topic":cfg.get("topic"),"narration_source":narration_source,"audio_seconds":round(total_audio,2),"scene_count":len(scenes),"resolution":f"{width}x{height}","fps":fps,"outputs":["documentary.mp4","documentary.srt","credits.csv"],"checks":{"mp4_exists":mp4.exists(),"srt_exists":srt.exists(),"audio_present":True,"external_media_licenses":"not_applicable_original_graphics"}}
        (out/"qa.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
        print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__": main()
