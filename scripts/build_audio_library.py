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
    duration = 1.15
    count = int(RATE * duration)
    noise = 0.0
    samples = []
    for i in range(count):
        t = i / RATE
        x = i / count
        raw = RNG.uniform(-1, 1)
        noise = 0.72 * noise + 0.28 * raw
        sweep = math.sin(math.pi * x) ** 1.6
        tone = math.sin(2 * math.pi * (180 + 900 * x) * t)
        samples.append((0.20 * raw + 0.12 * noise + 0.035 * tone) * sweep)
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


if __name__ == "__main__":
    build_bed()
    build_whoosh()
    build_impact()
    build_sting()
    build_click()
    build_riser()
    print(f"Audio library generated: {OUT}")
