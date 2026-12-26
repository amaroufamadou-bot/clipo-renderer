#!/usr/bin/env python3
"""Generate French character dialogue and an original suspense bed for Léo & Mia."""
import argparse, json, math, shutil, subprocess, tempfile
from pathlib import Path

def run(args):
    subprocess.run(args, check=True)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("story",type=Path)
    ap.add_argument("--output",type=Path,default=Path("leo-mia-horror-audio.wav"))
    args=ap.parse_args()
    data=json.loads(args.story.read_text(encoding="utf-8"))
    duration=int(data["duration_seconds"])
    ffmpeg=shutil.which("ffmpeg"); espeak=shutil.which("espeak-ng")
    if not ffmpeg or not espeak:
        raise SystemExit("ffmpeg and espeak-ng are required for free French audio.")
    scenes=data["scenes"]
    with tempfile.TemporaryDirectory(prefix="leo-mia-horror-audio-") as tmp:
        tmp=Path(tmp); inputs=[]; offsets=[]; elapsed=0
        for i,scene in enumerate(scenes):
            line=(scene.get("line") or "").strip()
            speaker=scene.get("speaker","Léo" if i%2==0 else "Mia")
            if line:
                voice="fr+m3" if speaker=="Léo" else "fr+f3"
                raw=tmp/f"voice-{i}.wav"; clean=tmp/f"voice-{i}-processed.wav"
                run([espeak,"-v",voice,"-s","132","-a","165","-p","38" if speaker=="Léo" else "52","-w",str(raw),line])
                # Gentle pitch weight, restrained saturation and a short eerie room tail.
                shifted_rate=22920 if speaker=="Léo" else 23640
                run([ffmpeg,"-y","-loglevel","error","-i",str(raw),"-af",
                     f"asetrate={shifted_rate},aresample=24000,atempo={24000/shifted_rate:.5f},highpass=f=95,lowpass=f=6200,acompressor=threshold=-22dB:ratio=2.0:attack=12:release=100,aecho=0.8:0.65:55:0.12",
                     "-ar","24000","-ac","1","-c:a","pcm_s16le",str(clean)])
                inputs.append(clean); offsets.append((elapsed+4)*1000)
            elapsed += int(scene["duration_seconds"])
        ambience=tmp/"ambience.wav"
        run([ffmpeg,"-y","-loglevel","error","-f","lavfi","-i",
             f"anoisesrc=color=pink:amplitude=0.035:sample_rate=24000:duration={duration}",
             "-f","lavfi","-i",f"sine=frequency=47:sample_rate=24000:duration={duration}",
             "-filter_complex","[0:a]lowpass=f=520,volume=0.16[n];[1:a]volume=0.16[d];[n][d]amix=inputs=2:duration=first,afade=t=out:st="+str(max(0,duration-4))+":d=4[a]",
             "-map","[a]","-ar","24000","-ac","1","-c:a","pcm_s16le",str(ambience)])
        cmd=[ffmpeg,"-y","-loglevel","error","-i",str(ambience)]
        for p in inputs: cmd += ["-i",str(p)]
        graph=[]
        for i,delay in enumerate(offsets, start=1):
            graph.append(f"[{i}:a]adelay={delay}|{delay},volume=1.15[v{i}]")
        labels="[0:a]"+"".join(f"[v{i}]" for i in range(1,len(inputs)+1))
        graph.append(f"{labels}amix=inputs={len(inputs)+1}:duration=first:dropout_transition=0,alimiter=limit=0.92[out]")
        cmd += ["-filter_complex",";".join(graph),"-map","[out]","-t",str(duration),"-ar","24000","-ac","1","-c:a","pcm_s16le",str(args.output)]
        run(cmd)
    print(f"Generated {duration}s French dialogue and suspense ambience: {args.output}")

if __name__=="__main__": main()
