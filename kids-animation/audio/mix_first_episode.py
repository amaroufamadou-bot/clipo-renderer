#!/usr/bin/env python3
"""Mix the original gentle Léo & Mia audio pack into a 30-second episode."""
from pathlib import Path
import wave, struct, math
RATE=24000
DURATION=30.0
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
                v*=min(1.0,max(0.0,remain/2.0))
            base[offset+i]+=v*gain
    else:
        for i,v in enumerate(samples[:max(0,N-offset)]):
            base[offset+i]+=v*gain

p=Path("audio-assets/generated")
add(p/"gentle_story_music_loop.wav",0,0.22,loop=True,fade_out=True)
add(p/"garden_birds_ambience.wav",0,0.18,loop=True,fade_out=True)
add(p/"balloon_bounce.wav",7.0,0.72)
add(p/"magic_sparkle.wav",12.0,0.62)
add(p/"gentle_whoosh.wav",18.0,0.48)
add(p/"balloon_bounce.wav",19.0,0.65)
add(p/"soft_pop.wav",24.0,0.48)
add(p/"happy_chime.wav",26.0,0.60)
out=Path("leo-mia-episode-mix.wav")
with wave.open(str(out),"wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
    w.writeframes(b"".join(struct.pack("<h",int(max(-0.9,min(0.9,v))*32767)) for v in base))
print("Mixed original music, garden ambience and 6 gentle sound cues:",out)
