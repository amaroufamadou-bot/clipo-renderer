#!/usr/bin/env python3
"""Build a five-minute mix with original SFX and two distinct French synthetic voices."""
from pathlib import Path
import subprocess
import tempfile
import wave
import struct

RATE = 24000
DURATION = 300.0
N = int(RATE * DURATION)
base = [0.0] * N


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

# One short voice performance is synchronized to the six-scene visual reel.
# It is repeated with the reel; these are synthetic adult voice variants, not child clones.
dialogue = [
    (0.7, "fr+m3", "Bonjour les amis ! Quelle belle journée pour jouer !"),
    (4.7, "fr+f3", "Oh ! Regardez ce joli ballon !"),
    (8.7, "fr+m3", "Boum, boum ! Le ballon rebondit doucement !"),
    (12.7, "fr+f3", "À toi de jouer, Léo ! On partage !"),
    (16.7, "fr+m3", "Youpi ! Jouer ensemble, c'est encore plus amusant !"),
    (20.7, "fr+f3", "Bravo les amis ! À bientôt !")
]

with tempfile.TemporaryDirectory(prefix="leo-mia-voices-") as tmp:
    tmp = Path(tmp)
    voice_reel = [0.0] * int(24 * RATE)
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
        clip = read_wav(clean)
        offset = int(start * RATE)
        for i, sample in enumerate(clip[:max(0, len(voice_reel) - offset)]):
            voice_reel[offset + i] += sample * 0.72

    # Repeat the 24-second dialogue bed over the five-minute visual loop.
    for i in range(N):
        base[i] += voice_reel[i % len(voice_reel)] * 0.78

out = Path("leo-mia-episode-mix.wav")
with wave.open(str(out), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(RATE)
    w.writeframes(b"".join(
        struct.pack("<h", int(max(-0.9, min(0.9, value)) * 32767))
        for value in base
    ))
print("Created 5-minute music, ambience, SFX and two-voice French dialogue mix:", out)
