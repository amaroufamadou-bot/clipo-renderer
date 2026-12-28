#!/usr/bin/env python3
"""Build a deterministic, original audio asset library for Wealth Factory."""
from __future__ import annotations
import math
import random
import struct
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "audio" / "generated"
RATE = 48000
RNG = random.Random(20261228)


def write_wav(name: str, samples: list[float]) -> None:
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        frames = bytearray()
        for value in samples:
            value = max(-0.96, min(0.96, value))
            packed = struct.pack("<h", int(value * 32767))
            frames.extend(packed)
            frames.extend(packed)
        wav.writeframes(frames)


def envelope(t: float, duration: float, attack: float = 0.4, release: float = 1.0) -> float:
    return min(1.0, t / max(attack, 0.001), (duration - t) / max(release, 0.001))


def build_bed() -> None:
    duration = 48.0
    count = int(RATE * duration)
    phases = [0.0] * 5
    freqs = [55.0, 82.41, 110.0, 164.81, 220.0]
    samples = []
    for i in range(count):
        t = i / RATE
        env = 0.72 + 0.16 * math.sin(2 * math.pi * 0.035 * t)
        pad = 0.0
        for j, freq in enumerate(freqs):
            phases[j] += 2 * math.pi * freq / RATE
            pad += math.sin(phases[j] + 0.18 * math.sin(2 * math.pi * (0.025 + j * 0.004) * t)) / (j + 1)
        pulse = (0.5 + 0.5 * math.sin(2 * math.pi * 0.5 * t)) ** 5
        shimmer = math.sin(2 * math.pi * (660 + 16 * math.sin(2 * math.pi * 0.08 * t)) * t)
        value = env * (0.027 * pad + 0.008 * pulse * math.sin(2 * math.pi * 55 * t) + 0.0025 * shimmer)
        samples.append(value)
    write_wav("ambience-bed.wav", samples)


def build_whoosh() -> None:
    """A short, soft tonal sweep for chapter boundaries; deliberately not noisy."""
    duration = 0.62
    count = int(RATE * duration)
    samples = []
    for i in range(count):
        t = i / RATE
        x = i / max(1, count - 1)
        sweep = math.sin(math.pi * x) ** 1.7
        freq = 360.0 + 300.0 * x
        tone = math.sin(2 * math.pi * freq * t)
        warm_harmonic = math.sin(2 * math.pi * (freq * 0.5) * t)
        samples.append((0.055 * tone + 0.018 * warm_harmonic) * sweep)
    write_wav("transition-whoosh.wav", samples)


def build_impact() -> None:
    duration = 0.72
    count = int(RATE * duration)
    samples = []
    for i in range(count):
        t = i / RATE
        decay = math.exp(-7.0 * t)
        pitch = 76 - 24 * min(1.0, t / 0.22)
        body = math.sin(2 * math.pi * pitch * t)
        click = RNG.uniform(-1, 1) * math.exp(-55 * t)
        samples.append((0.42 * body + 0.12 * click) * decay)
    write_wav("impact-deep.wav", samples)


def build_sting() -> None:
    duration = 1.1
    count = int(RATE * duration)
    samples = []
    for i in range(count):
        t = i / RATE
        fade = min(1.0, t / 0.025) * max(0.0, (duration - t) / 0.48)
        chord = (math.sin(2 * math.pi * 440 * t) +
                 0.55 * math.sin(2 * math.pi * 554.37 * t) +
                 0.32 * math.sin(2 * math.pi * 659.25 * t))
        samples.append(0.075 * chord * fade)
    write_wav("chapter-sting.wav", samples)


def build_click() -> None:
    duration = 0.18
    count = int(RATE * duration)
    samples = []
    for i in range(count):
        t = i / RATE
        samples.append(0.16 * RNG.uniform(-1, 1) * math.exp(-38 * t) +
                       0.12 * math.sin(2 * math.pi * 1500 * t) * math.exp(-42 * t))
    write_wav("editorial-click.wav", samples)


def build_riser() -> None:
    duration = 1.8
    count = int(RATE * duration)
    samples = []
    for i in range(count):
        t = i / RATE
        x = t / duration
        noise = RNG.uniform(-1, 1)
        tone = math.sin(2 * math.pi * (110 + 700 * x) * t)
        samples.append((0.045 * noise + 0.025 * tone) * (x ** 1.8))
    write_wav("short-riser.wav", samples)


def build_music(name: str, bpm: int, progression: list[tuple[int, ...]], duration: float = 48.0) -> None:
    """Create a quiet, original vintage-piano-inspired finance bed (no samples)."""
    count = int(RATE * duration)
    beat = 60.0 / bpm
    bar = beat * 4
    samples = [0.0] * count
    # Sparse, warm chord voicings: low-mid register, rounded harmonics, no bright lead.
    roots = [48, 53, 57, 50, 48, 53, 55, 57]
    for bar_index in range(int(math.ceil(duration / bar))):
        chord = progression[bar_index % len(progression)]
        base = roots[bar_index % len(roots)]
        bar_start = bar_index * bar
        # A soft chord on beat one and a very light answering note on beat three.
        events = [(0.0, [base + n for n in chord[:3]], 0.34),
                  (2.0 * beat, [base + chord[2] + 12], 0.15)]
        for offset, notes, gain in events:
            start = int((bar_start + offset) * RATE)
            for semitone in notes:
                freq = 440.0 * (2.0 ** ((semitone - 69) / 12.0))
                length = min(int(2.2 * RATE), count - start)
                phase = 0.0
                for j in range(max(0, length)):
                    t = j / RATE
                    # Rounded piano-like partials with a quick soft attack and long decay.
                    env = (1.0 - math.exp(-t / 0.028)) * math.exp(-t / 0.92)
                    tone = (math.sin(phase) + 0.22 * math.sin(2 * phase) + 0.07 * math.sin(3 * phase))
                    samples[start + j] += gain * 0.020 * env * tone / max(1, len(notes))
                    phase += 2 * math.pi * freq / RATE
    # A quiet, steady low-register pulse provides a subtle period-finance character.
    for i in range(count):
        t = i / RATE
        pulse = 0.5 + 0.5 * math.sin(2 * math.pi * (bpm / 60.0) * t)
        bass = math.sin(2 * math.pi * 55.0 * t) * (0.0015 + 0.0007 * pulse)
        edge = min(1.0, t / 0.08, (duration - t) / 0.08)
        samples[i] = (samples[i] + bass) * max(0.0, edge)
    write_wav(name, samples)

def build_music_library() -> None:
    # Original gentle ragtime-era-inspired harmonic colour, not a quotation of a historic tune.
    build_music("music-finance-dynamic.wav", 82,
                [(0, 4, 7), (5, 9, 12), (2, 5, 9), (7, 11, 14)])
    build_music("music-explainer-focus.wav", 76,
                [(0, 4, 7), (5, 9, 12), (3, 7, 10), (7, 11, 14)])
    build_music("music-suspense-reveal.wav", 78,
                [(0, 3, 7), (5, 8, 12), (2, 5, 9), (7, 10, 14)])


if __name__ == "__main__":
    build_bed()
    build_whoosh()
    build_impact()
    build_sting()
    build_click()
    build_riser()
    build_music_library()
    print(f"Audio library generated: {OUT}")
