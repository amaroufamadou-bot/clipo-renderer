#!/usr/bin/env python3
"""Create an original, royalty-free-by-authorship starter sound pack using only Python's standard library.

No API, model download, paid service, or external audio asset is used.
Outputs are gentle, short WAV effects for preschool animation.
"""
from pathlib import Path
import math, random, wave, struct

RATE = 24000
OUT = Path("audio-assets/generated")
random.seed(24)

def write_wav(path, samples):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        frames = bytearray()
        for x in samples:
            x = max(-0.95, min(0.95, x))
            frames += struct.pack("<h", int(x * 32767))
        w.writeframes(frames)

def envelope(t, duration, attack=.02, release=.15):
    return min(1.0, t/max(attack, 1e-4), max(0.0, (duration-t)/max(release, 1e-4)))

def chirp(duration, start_hz, end_hz, volume=.2, harmonics=1):
    n = int(RATE*duration); out=[]; phase=0.0
    for i in range(n):
        t=i/RATE; p=t/duration
        f=start_hz+(end_hz-start_hz)*p
        phase += 2*math.pi*f/RATE
        e=envelope(t,duration,.015,min(.22,duration*.35))
        v=sum(math.sin(phase*k)/(k**1.25) for k in range(1,harmonics+1))
        out.append(volume*e*v)
    return out

def noise(duration, volume=.08, decay=True):
    n=int(RATE*duration); out=[]
    for i in range(n):
        t=i/RATE
        e=(1-t/duration) if decay else .65+.12*math.sin(2*math.pi*.7*t)
        out.append(random.uniform(-1,1)*volume*e)
    return out

def mix(*tracks):
    size=max(map(len,tracks)); out=[0.0]*size
    for tr in tracks:
        for i,v in enumerate(tr): out[i]+=v
    return [v/max(1,len(tracks)*.72) for v in out]

def silence(d): return [0.0]*int(RATE*d)

def save(name, samples):
    write_wav(OUT/(name+".wav"), samples)

# Rounded, soft cartoon effects; no sudden loud transients.
save("balloon_bounce", mix(chirp(.48, 260, 145, .34, 2), chirp(.24, 720, 390, .08)))
save("magic_sparkle", mix(chirp(1.15, 1050, 1850, .20, 3), chirp(.85, 1450, 2300, .10, 2)))
save("gentle_whoosh", noise(.7,.12))
save("soft_pop", mix(chirp(.18, 520, 260, .23, 2), noise(.12,.06)))
save("happy_chime", mix(chirp(.75, 660, 990, .20, 3), chirp(.95, 880, 1320, .11, 2)))
# Soft outdoor ambience with sparse bird-like whistles.
birds = silence(12)
for at, a, b in [(0.8,1700,2400),(3.1,2100,1550),(5.4,1500,2200),(8.6,2300,1750),(10.2,1650,2450)]:
    tone=chirp(.42,a,b,.10,2); start=int(at*RATE)
    for j,v in enumerate(tone): birds[start+j]+=v
save("garden_birds_ambience", mix(noise(12,.035,False), birds))
# Original calm marimba-like 4-bar loop, deliberately sparse and quiet.
notes=[523.25,659.25,783.99,659.25,587.33,698.46,880.0,698.46,
       523.25,659.25,783.99,1046.5,783.99,659.25,587.33,523.25]
music=[]
for f in notes:
    music += chirp(.42,f,f*.985,.12,3) + silence(.08)
save("gentle_story_music_loop", music)
print("Created:", *sorted(p.name for p in OUT.glob("*.wav")), sep="\n- ")
