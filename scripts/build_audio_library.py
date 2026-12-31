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
    """Clear, short cinematic sweep with a soft low-frequency landing."""
    duration = 0.95
    count = int(RATE * duration)
    samples = []
    for i in range(count):
        t = i / RATE
        x = i / max(1, count - 1)
        sweep = math.sin(math.pi * x) ** 1.15
        freq = 250.0 + 720.0 * x
        tone = math.sin(2 * math.pi * freq * t)
        warm_harmonic = math.sin(2 * math.pi * (freq * 0.5) * t)
        impact_env = math.exp(-max(0.0, t - 0.58) * 13.0) if t >= 0.58 else 0.0
        impact = math.sin(2 * math.pi * 92.0 * t) * impact_env
        samples.append((0.145 * tone + 0.038 * warm_harmonic) * sweep + 0.12 * impact)
    write_wav("transition-whoosh.wav", samples)


if __name__ == "__main__":
    build_whoosh()
    print(f"Chapter transition cue generated: {OUT / 'transition-whoosh.wav'}")
