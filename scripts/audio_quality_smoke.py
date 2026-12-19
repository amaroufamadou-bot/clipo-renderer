#!/usr/bin/env python3
"""Generate and objectively inspect a Kokoro English narration sample."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import soundfile as sf
from kokoro import KPipeline

TEXT = (
    "Building wealth is not only about earning more money. It is about understanding "
    "how your decisions compound over time. Start with a clear plan, keep your costs "
    "under control, and give good habits enough time to work. Small choices can make "
    "a meaningful difference when you repeat them consistently."
)
VOICE = "am_michael"
SPEED = 0.90
OUT = Path("audio-smoke-output")
OUT.mkdir(parents=True, exist_ok=True)


def main() -> None:
    pipeline = KPipeline(lang_code="a")
    chunks: list[np.ndarray] = []
    for _, _, audio in pipeline(TEXT, voice=VOICE, speed=SPEED):
        if audio is not None and len(audio):
            chunks.append(np.asarray(audio, dtype=np.float32).reshape(-1))
    if not chunks:
        raise SystemExit("Kokoro returned no audio.")
    audio = np.concatenate(chunks)
    sample_rate = 24000
    if not np.isfinite(audio).all():
        raise SystemExit("Audio contains NaN or infinite samples.")
    duration = len(audio) / sample_rate
    peak = float(np.max(np.abs(audio)))
    rms = float(np.sqrt(np.mean(np.square(audio, dtype=np.float64))))
    clipping = float(np.mean(np.abs(audio) >= 0.999))
    if not 8.0 <= duration <= 35.0:
        raise SystemExit(f"Unexpected narration duration: {duration:.2f}s")
    if not 0.015 <= rms <= 0.35:
        raise SystemExit(f"Audio RMS outside safe range: {rms:.4f}")
    if peak > 0.9995 or clipping > 0.0001:
        raise SystemExit(f"Audio clipping detected: peak={peak:.5f}, ratio={clipping:.6%}")
    wav = OUT / "kokoro-am-michael-090.wav"
    sf.write(wav, audio, sample_rate, subtype="PCM_16")
    report = {
        "status": "PASS",
        "engine": "Kokoro",
        "voice": VOICE,
        "speed": SPEED,
        "sample_rate_hz": sample_rate,
        "duration_seconds": round(duration, 3),
        "rms": round(rms, 6),
        "peak": round(peak, 6),
        "clipping_ratio": round(clipping, 8),
        "note": "Technical audio checks only; human listening is still needed to judge naturalness and pronunciation."
    }
    (OUT / "audio-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
