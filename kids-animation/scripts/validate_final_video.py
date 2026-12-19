#!/usr/bin/env python3
"""Technical MP4 gate for preschool episodes. Requires ffprobe and ffmpeg."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path


def run(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, text=True, capture_output=True, check=False)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("video", nargs="?", default="leo-mia-first-episode.mp4")
    parser.add_argument("--duration", type=float, default=300.0)
    parser.add_argument("--width", type=int, default=720)
    parser.add_argument("--height", type=int, default=1280)
    args = parser.parse_args()
    path = Path(args.video)
    if not path.is_file() or path.stat().st_size < 1_000_000:
        raise SystemExit(f"VIDEO QC FAILED: missing or implausibly small MP4: {path}")

    probe = run([
        "ffprobe", "-v", "error", "-show_streams", "-show_format",
        "-of", "json", str(path)
    ])
    if probe.returncode:
        raise SystemExit(f"VIDEO QC FAILED: ffprobe could not read MP4: {probe.stderr[-1200:]}")
    try:
        info = json.loads(probe.stdout)
    except json.JSONDecodeError:
        raise SystemExit("VIDEO QC FAILED: ffprobe returned invalid JSON")
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not video or not audio:
        raise SystemExit("VIDEO QC FAILED: both video and audio streams are required")
    if video.get("codec_name") != "h264":
        raise SystemExit(f"VIDEO QC FAILED: expected H.264, got {video.get('codec_name')}")
    if (video.get("width"), video.get("height")) != (args.width, args.height):
        raise SystemExit(
            f"VIDEO QC FAILED: expected {args.width}x{args.height}, "
            f"got {video.get('width')}x{video.get('height')}"
        )
    duration = float(info.get("format", {}).get("duration", 0))
    if abs(duration - args.duration) > 0.15:
        raise SystemExit(f"VIDEO QC FAILED: expected {args.duration:.2f}s, got {duration:.3f}s")

    black = run([
        "ffmpeg", "-hide_banner", "-i", str(path), "-vf",
        "blackdetect=d=2.0:pix_th=0.98", "-an", "-f", "null", "-"
    ])
    if black.returncode:
        raise SystemExit(f"VIDEO QC FAILED: black-frame scan failed: {black.stderr[-1200:]}")
    long_black = re.findall(r"black_duration:([0-9.]+)", black.stderr)
    bad_black = [float(value) for value in long_black if float(value) >= 2.0]
    if bad_black:
        raise SystemExit(f"VIDEO QC FAILED: detected long black segments: {bad_black}")

    print(
        "VIDEO QC PASSED | "
        f"duration={duration:.2f}s | {video['width']}x{video['height']} | "
        f"video={video.get('codec_name')} | audio={audio.get('codec_name')} | "
        "no black segment >=2s detected"
    )


if __name__ == "__main__":
    main()
