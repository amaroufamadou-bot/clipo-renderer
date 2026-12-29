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
    """Create a smooth, original vintage chamber bed: no beat, clicks, ticks or percussive pulse."""
    count = int(RATE * duration)
    samples = [0.0] * count
    roots = [48, 53, 57, 50, 48, 53, 55, 57]
    chord_duration = 8.0
    for chord_index, start_time in enumerate([i * chord_duration for i in range(int(math.ceil(duration / chord_duration)))]):
        chord = progression[chord_index % len(progression)]
        base = roots[chord_index % len(roots)]
        start = int(start_time * RATE)
        end = min(count, int((start_time + chord_duration) * RATE))
        length = max(0, end - start)
        notes = [base + n for n in chord[:3]]
        for semitone in notes:
            freq = 440.0 * (2.0 ** ((semitone - 69) / 12.0))
            phase = 0.0
            for j in range(length):
                t = j / RATE
                attack = min(1.0, t / 1.8)
                release = min(1.0, max(0.0, (length / RATE - t) / 1.8))
                env = attack * release
                tone = math.sin(phase) + 0.12 * math.sin(2 * phase) + 0.035 * math.sin(3 * phase)
                gentle = 0.94 + 0.06 * math.sin(2 * math.pi * 0.07 * (start_time + t))
                samples[start + j] += 0.012 * env * gentle * tone / len(notes)
                phase += 2 * math.pi * freq / RATE
    # No bass pulse, metronome, clicks, percussion, noise or repeated rhythmic accents.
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
