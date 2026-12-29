#!/usr/bin/env python3
"""Build the single restrained chapter-transition cue used by the long-form renderer."""
from __future__ import annotations
import math
import struct
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "audio" / "generated"
RATE = 48000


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


def build_whoosh() -> None:
    """A short, soft tonal sweep for chapter boundaries; no noise or percussion."""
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


if __name__ == "__main__":
    build_whoosh()
    print(f"Chapter transition cue generated: {OUT / 'transition-whoosh.wav'}")
