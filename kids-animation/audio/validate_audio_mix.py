#!/usr/bin/env python3
"""Fail-closed technical checks for the Léo & Mia five-minute audio mix.

Uses only the Python standard library. This does not certify artistic quality;
it catches malformed, silent, clipped, mistimed, or incomplete audio exports.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import wave
from pathlib import Path

EXPECTED_SECONDS = 300.0
EXPECTED_RATE = 24000
MAX_PEAK = 0.985
MIN_RMS = 0.003
MAX_RMS = 0.45


def fail(message: str) -> None:
    raise SystemExit(f"AUDIO QC FAILED: {message}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--wav", default="leo-mia-episode-mix.wav")
    parser.add_argument("--timing", default="leo-mia-dialogue-timing.json")
    args = parser.parse_args()
    wav_path, timing_path = Path(args.wav), Path(args.timing)
    if not wav_path.is_file() or wav_path.stat().st_size < 1000:
        fail(f"missing or empty mix: {wav_path}")
    if not timing_path.is_file():
        fail(f"missing dialogue timing file: {timing_path}")

    with wave.open(str(wav_path), "rb") as audio:
        channels = audio.getnchannels()
        width = audio.getsampwidth()
        rate = audio.getframerate()
        frames = audio.getnframes()
        duration = frames / rate if rate else 0
        if channels != 1 or width != 2 or rate != EXPECTED_RATE:
            fail(f"expected mono 16-bit PCM at {EXPECTED_RATE} Hz; got {channels}ch/{width * 8}bit/{rate}Hz")
        if abs(duration - EXPECTED_SECONDS) > 0.02:
            fail(f"expected {EXPECTED_SECONDS:.1f}s, got {duration:.3f}s")
        peak = 0.0
        square_sum = 0.0
        sample_count = 0
        clipped = 0
        # Stream in blocks so the checker does not load the full mix into memory.
        while True:
            raw = audio.readframes(rate * 5)
            if not raw:
                break
            import array
            block = array.array("h")
            block.frombytes(raw)
            if __import__("sys").byteorder != "little":
                block.byteswap()
            for sample in block:
                value = sample / 32768.0
                magnitude = abs(value)
                peak = max(peak, magnitude)
                square_sum += value * value
                sample_count += 1
                clipped += magnitude >= 0.999
        rms = math.sqrt(square_sum / max(1, sample_count))

    if peak < 0.02:
        fail(f"mix is effectively silent (peak={peak:.4f})")
    if peak > MAX_PEAK or clipped:
        fail(f"mix is clipped/too hot (peak={peak:.4f}, clipped_samples={clipped})")
    if not MIN_RMS <= rms <= MAX_RMS:
        fail(f"mix loudness outside conservative technical bounds (RMS={rms:.4f})")

    try:
        timing = json.loads(timing_path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(f"invalid dialogue timing JSON: {exc}")
    if not isinstance(timing, list) or len(timing) < 10:
        fail("dialogue timing must contain at least 10 dialogue events")
    previous_end = 0.0
    speakers = set()
    for i, event in enumerate(timing, 1):
        if not isinstance(event, dict):
            fail(f"dialogue event {i} is not an object")
        speaker = event.get("speaker")
        start, end = event.get("start_seconds"), event.get("end_seconds")
        if speaker not in {"Léo", "Mia"}:
            fail(f"dialogue event {i} has unknown speaker")
        if (isinstance(start, bool) or isinstance(end, bool) or
                not isinstance(start, (int, float)) or not isinstance(end, (int, float)) or
                not 0 <= start < end <= EXPECTED_SECONDS):
            fail(f"dialogue event {i} has invalid time range")
        if start < previous_end - 0.05:
            fail(f"dialogue events overlap or are out of order near event {i}")
        previous_end = end
        speakers.add(speaker)
    if speakers != {"Léo", "Mia"}:
        fail("both Léo and Mia must have dialogue")

    print(
        "AUDIO QC PASSED | "
        f"duration={duration:.2f}s | rate={rate}Hz | peak={peak:.3f} | "
        f"RMS={rms:.3f} | dialogue_events={len(timing)} | speakers=Léo,Mia"
    )


if __name__ == "__main__":
    main()
