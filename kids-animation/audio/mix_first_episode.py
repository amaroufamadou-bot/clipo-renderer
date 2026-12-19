#!/usr/bin/env python3
"""Mix original gentle Léo & Mia audio into a five-minute episode."""
from pathlib import Path
import wave, struct
RATE=24000
DURATION=300.0
N=int(RATE*DURATION)
base=[0.0]*N

def read_wav(path):
    with wave.open(str(path),"rb") as w:
        assert w.getnchannels()==1 and w.getsampwidth()==2 and w.getframerate()==RATE
        raw=w.readframes(w.getnframes())
    vals=struct.unpack("<"+"h"*(len(raw)//2),raw)
    return [v/32768 for v in vals]

def add(path, start, gain, loop=False, fade_out=False):
    samples=read_wav(path)
    offset=int(start*RATE)
    if loop and samples:
        for i in range(max(0,N-offset)):
            v=samples[i%len(samples)]
            if fade_out:
                remain=(N-offset-i)/RATE
                v*=min(1.0,max(0.0,remain/4.0))
            base[offset+i]+=v*gain
    else:
        for i,v in enumerate(samples[:max(0,N-offset)]):
            base[offset+i]+=v*gain

p=Path("audio-assets/generated")
add(p/"gentle_story_music_loop.wav",0,0.20,loop=True,fade_out=True)
add(p/"garden_birds_ambience.wav",0,0.15,loop=True,fade_out=True)
for at, name, gain in [
    (8,"balloon_bounce.wav",0.65),(35,"magic_sparkle.wav",0.55),
    (62,"gentle_whoosh.wav",0.40),(75,"balloon_bounce.wav",0.62),
    (108,"soft_pop.wav",0.40),(132,"happy_chime.wav",0.55),
    (158,"balloon_bounce.wav",0.62),(185,"gentle_whoosh.wav",0.40),
    (212,"magic_sparkle.wav",0.52),(238,"soft_pop.wav",0.40),
    (265,"happy_chime.wav",0.58),(286,"happy_chime.wav",0.45)
]:
    add(p/name,at,gain)
out=Path("leo-mia-episode-mix.wav")
with wave.open(str(out),"wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
    w.writeframes(b"".join(struct.pack("<h",int(max(-0.9,min(0.9,v))*32767)) for v in base))
print("Mixed five minutes of original music, garden ambience and gentle sound cues:",out)
