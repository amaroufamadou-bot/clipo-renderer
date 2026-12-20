#!/usr/bin/env python3
"""Build a five-minute mix with original SFX and natural French Pocket TTS narration."""
from pathlib import Path
import json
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
# Six distinct musical arrangements replace the old single 8-second loop.
# Each cue is looped only within its own 50-second story chapter.
for scene_index in range(6):
    add(assets / ("preschool_theme_scene_" + str(scene_index) + ".wav"),
        scene_index * 50.0, 0.23, loop=True, fade_out=(scene_index == 5))
add(assets / "garden_birds_ambience.wav", 0, 0.045, loop=True, fade_out=True)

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
# Natural French neural narration using Kyutai Pocket TTS (Estelle); not a cloned child voice.
dialogue = [
    (3, "fr+m3", "Coucou, Mia ! Tu viens jouer avec moi ?"),
    (8, "fr+f3", "Bonjour, Léo ! Oui ! Quel beau jardin aujourd'hui !"),
    (16, "fr+m3", "Regarde ! J'ai apporté mon ballon préféré."),
    (24, "fr+f3", "Oh ! Il est magnifique, tout rond et tout coloré !"),
    (53, "fr+f3", "Est-ce que je peux jouer avec toi ?"),
    (60, "fr+m3", "Euh… Je ne sais pas. C'est mon ballon préféré."),
    (70, "fr+f3", "D'accord. Je peux attendre. J'aimerais jouer avec toi."),
    (82, "fr+m3", "Tu as vraiment envie de jouer ?"),
    (103, "fr+f3", "Quand je ne peux pas jouer, je suis un peu déçue."),
    (111, "fr+m3", "Oh… Je ne voulais pas te rendre triste."),
    (121, "fr+f3", "On peut trouver une idée ensemble."),
    (133, "fr+m3", "J'ai une idée ! On pourrait jouer chacun notre tour !"),
    (153, "fr+m3", "Je te le passe, Mia. À toi !"),
    (160, "fr+f3", "Merci, Léo ! Je te le renvoie !"),
    (171, "fr+m3", "Bien joué ! Maintenant, à moi !"),
    (183, "fr+f3", "Et après, encore à moi !"),
    (203, "fr+f3", "Tu vois, Léo ? À deux, c'est encore plus amusant !"),
    (212, "fr+m3", "Tu as raison, Mia. Je suis content de partager."),
    (223, "fr+f3", "Et moi, je suis contente de jouer avec toi !"),
    (235, "fr+m3", "On recommence ?"),
    (243, "fr+f3", "Oui ! Une dernière passe… et hop !"),
    (253, "fr+m3", "Aujourd'hui, j'ai appris qu'on peut partager."),
    (263, "fr+f3", "Et quand on attend son tour, tout le monde joue."),
    (275, "fr+m3", "Merci, Mia, d'avoir joué avec moi !"),
    (283, "fr+f3", "À bientôt, les amis ! Jouer ensemble, c'est merveilleux !")
]

dialogue_timing = []
with tempfile.TemporaryDirectory(prefix="leo-mia-voices-") as tmp:
    tmp = Path(tmp)
    for index, (start, voice, words) in enumerate(dialogue):
        raw = tmp / f"voice-{index}.wav"
        clean = tmp / f"voice-{index}-24k.wav"
        # Pocket TTS is a CPU neural model with native French support.
        # Keep one coherent, warm French voice rather than pitch-shifting synthetic speech.
        subprocess.run(
            ["pocket-tts", "generate", "--language", "french_24l",
             "--voice", "estelle", "--text", words, "--output-path", str(raw)],
            check=True
        )
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw),
             "-ac", "1", "-ar", str(RATE), "-c:a", "pcm_s16le", str(clean)],
            check=True
        )
        samples = read_wav(clean)
        # Short fades prevent clicks; foreground the French dialogue.
        samples = list(samples)
        fade_n = min(int(0.035 * RATE), max(1, len(samples) // 3))
        for j in range(fade_n):
            ramp = j / fade_n
            samples[j] *= ramp
            samples[-1-j] *= ramp
        add_samples(samples, start, 0.94)
        dialogue_timing.append({
            "speaker": "Léo" if voice == "fr+m3" else "Mia",
            "start_seconds": float(start),
            "end_seconds": float(start) + len(samples) / RATE
        })

Path("leo-mia-dialogue-timing.json").write_text(json.dumps(dialogue_timing, ensure_ascii=False, indent=2), encoding="utf-8")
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
            int((0.88 * __import__("math").tanh(value / 0.88)) * 32767)
            for value in chunk
        ))
        if sys.byteorder != "little":
            pcm.byteswap()
        w.writeframesraw(pcm.tobytes())
print("Created 5-minute music, ambience, SFX and six scene-specific French dialogue lines:", out)
