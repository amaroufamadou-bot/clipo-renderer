#!/usr/bin/env python3
"""Build a five-minute mix with original SFX and two distinct French synthetic voices."""
from pathlib import Path
import subprocess
import tempfile
import wave
import struct
import sys
from array import array

RATE = 24000
DURATION = 300.0
N = int(RATE * DURATION)
base = array('f', [0.0]) * N


def read_wav(path):
    with wave.open(str(path), "rb") as w:
        if w.getnchannels() != 1 or w.getsampwidth() != 2 or w.getframerate() != RATE:
            raise ValueError(f"Unexpected WAV format: {path}")
        raw = w.readframes(w.getnframes())
    vals = struct.unpack("<" + "h" * (len(raw) // 2), raw)
    return [v / 32768 for v in vals]


def add_samples(samples, start, gain):
    offset = int(start * RATE)
    for i, value in enumerate(samples[:max(0, N - offset)]):
        base[offset + i] += value * gain


def add(path, start, gain, loop=False, fade_out=False):
    samples = read_wav(path)
    offset = int(start * RATE)
    if loop and samples:
        for i in range(max(0, N - offset)):
            value = samples[i % len(samples)]
            if fade_out:
                remain = (N - offset - i) / RATE
                value *= min(1.0, max(0.0, remain / 4.0))
            base[offset + i] += value * gain
    else:
        add_samples(samples, start, gain)


assets = Path("audio-assets/generated")
add(assets / "gentle_story_music_loop.wav", 0, 0.20, loop=True, fade_out=True)
add(assets / "garden_birds_ambience.wav", 0, 0.15, loop=True, fade_out=True)

for at, name, gain in [
    (8, "balloon_bounce.wav", 0.65), (35, "magic_sparkle.wav", 0.55),
    (62, "gentle_whoosh.wav", 0.40), (75, "balloon_bounce.wav", 0.62),
    (108, "soft_pop.wav", 0.40), (132, "happy_chime.wav", 0.55),
    (158, "balloon_bounce.wav", 0.62), (185, "gentle_whoosh.wav", 0.40),
    (212, "magic_sparkle.wav", 0.52), (238, "soft_pop.wav", 0.40),
    (265, "happy_chime.wav", 0.58), (286, "happy_chime.wav", 0.45)
]:
    add(assets / name, at, gain)

# Each line is performed once at the beginning of its matching 50-second scene.
# Voices are synthetic adult French voices, not imitations or clones of children.
dialogue = [
    (2, "fr+m3", "Bonjour les amis ! Quelle belle journée pour jouer !"),
    (52, "fr+f3", "Oh ! Regardez ce joli ballon !"),
    (102, "fr+m3", "Boum, boum ! Le ballon rebondit doucement !"),
    (152, "fr+m3", "À toi de jouer, Mia ! On partage !"),
    (202, "fr+m3", "Youpi ! Jouer ensemble, c'est encore plus amusant !"),
    (252, "fr+f3", "Bravo les amis ! À bientôt pour une nouvelle aventure !")
]

with tempfile.TemporaryDirectory(prefix="leo-mia-voices-") as tmp:
    tmp = Path(tmp)
    for index, (start, voice, words) in enumerate(dialogue):
        raw = tmp / f"voice-{index}.wav"
        clean = tmp / f"voice-{index}-24k.wav"
        subprocess.run(
            ["espeak-ng", "-v", voice, "-s", "142", "-a", "155", "-w", str(raw), words],
            check=True
        )
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw),
             "-ac", "1", "-ar", str(RATE), "-c:a", "pcm_s16le", str(clean)],
            check=True
        )
        add_samples(read_wav(clean), start, 0.72)

out = Path("leo-mia-episode-mix.wav")
with wave.open(str(out), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(RATE)
    # Convert and write in small chunks to limit peak memory.
    chunk_size = RATE * 5
    for start in range(0, N, chunk_size):
        chunk = base[start:start + chunk_size]
        pcm = array("h", (
            int(max(-0.9, min(0.9, value)) * 32767)
            for value in chunk
        ))
        if sys.byteorder != "little":
            pcm.byteswap()
        w.writeframesraw(pcm.tobytes())
print("Created 5-minute music, ambience, SFX and six scene-specific French dialogue lines:", out)
