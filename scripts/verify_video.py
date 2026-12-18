#!/usr/bin/env python3
"""Automated release gate for Wealth Factory / Clipo rendered videos."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

VIDEO = Path("output/clipo-video.mp4")
SRT = Path("output/subtitles.srt")
META = Path("output/metadata.json")
REPORT = Path("output/verification-report.json")

def run(args: list[str], *, capture: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(args, text=True, stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
                          stderr=subprocess.STDOUT if capture else subprocess.DEVNULL, check=False)

def main() -> int:
    checks: list[dict] = []
    warnings: list[str] = []
    def record(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "status": "PASS" if ok else "FAIL", "detail": detail})
    def warn(detail: str) -> None:
        warnings.append(detail)

    for binary in ("ffmpeg", "ffprobe"):
        if shutil.which(binary) is None:
            record(f"{binary} available", False, f"{binary} not found on PATH")
    if any(c["status"] == "FAIL" for c in checks):
        return finish(checks, warnings, 1)

    exists = VIDEO.is_file() and VIDEO.stat().st_size > 1_000_000
    record("MP4 exists and is non-trivial", exists,
           f"{VIDEO.stat().st_size:,} bytes" if VIDEO.exists() else "output/clipo-video.mp4 missing")
    if not exists:
        return finish(checks, warnings, 1)

    probe = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(VIDEO)])
    try:
        info = json.loads(probe.stdout)
    except Exception:
        record("ffprobe metadata readable", False, probe.stdout[-1000:])
        return finish(checks, warnings, 1)
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    record("video stream present", video is not None, str(video.get("codec_name")) if video else "No video stream")
    record("audio stream present", audio is not None, str(audio.get("codec_name")) if audio else "No audio stream")
    if not video or not audio:
        return finish(checks, warnings, 1)

    width, height = int(video.get("width", 0)), int(video.get("height", 0))
    record("vertical 9:16 resolution", width == 1080 and height == 1920, f"{width}x{height}; expected 1080x1920")
    record("H.264 video codec", video.get("codec_name") == "h264", str(video.get("codec_name")))
    record("AAC audio codec", audio.get("codec_name") == "aac", str(audio.get("codec_name")))
    fps_raw = video.get("avg_frame_rate", "0/1")
    try:
        num, den = fps_raw.split("/")
        fps = float(num) / float(den)
    except Exception:
        fps = 0.0
    record("frame rate near 30 fps", 29.0 <= fps <= 31.0, f"{fps:.3f} fps")
    duration = float(info.get("format", {}).get("duration") or 0)
    record("short-form duration", 20 <= duration <= 80, f"{duration:.2f}s; expected 20–80s")
    audio_duration = float(audio.get("duration") or duration)
    record("audio/video duration aligned", abs(audio_duration - duration) <= 1.5,
           f"video {duration:.2f}s / audio {audio_duration:.2f}s")
    bitrate = int(info.get("format", {}).get("bit_rate") or 0)
    record("reasonable encoded bitrate", bitrate >= 300_000, f"{bitrate:,} bit/s")

    if META.is_file():
        try:
            meta = json.loads(META.read_text(encoding="utf-8"))
            meta_duration = float(meta.get("duration_seconds") or 0)
            record("metadata JSON valid", True, f"title={meta.get('title', '(missing)')!r}")
            record("metadata duration consistent", meta_duration > 0 and abs(meta_duration-duration) <= 2.0,
                   f"metadata {meta_duration:.2f}s / MP4 {duration:.2f}s")
            record("metadata title present", bool(str(meta.get("title", "")).strip()), str(meta.get("title", ""))[:120])
        except Exception as exc:
            record("metadata JSON valid", False, str(exc))
    else:
        record("metadata JSON present", False, str(META))

    if SRT.is_file():
        content = SRT.read_text(encoding="utf-8-sig").strip()
        cues = re.findall(r"(?m)^\s*(\d{2}:\d{2}:\d{2},\d{3})\s+-->\s+(\d{2}:\d{2}:\d{2},\d{3})\s*$", content)
        def seconds(stamp: str) -> float:
            h, m, rest = stamp.split(":")
            sec, ms = rest.split(",")
            return int(h)*3600 + int(m)*60 + int(sec) + int(ms)/1000
        valid = bool(cues) and all(seconds(a) < seconds(b) and seconds(b) <= duration + 1.0 for a,b in cues)
        ordered = all(seconds(cues[i][0]) <= seconds(cues[i+1][0]) for i in range(len(cues)-1))
        text_lines = [line.strip() for line in content.splitlines() if line.strip() and "-->" not in line and not line.strip().isdigit()]
        record("SRT subtitles valid", valid and ordered, f"{len(cues)} cues; timestamps ordered and within video")
        record("subtitle text present", bool(text_lines), f"{len(text_lines)} subtitle lines")
    else:
        record("SRT subtitles present", False, str(SRT))

    # Decode the entire MP4, not just its header.
    decode = run(["ffmpeg", "-v", "error", "-i", str(VIDEO), "-f", "null", "-"])
    record("full MP4 decode", decode.returncode == 0, "No decode errors" if decode.returncode == 0 else decode.stdout[-1200:])

    # Inspect sound level and long gaps. A quiet section is reported, not automatically rejected,
    # because pauses can be intentional and the music bed is deliberately subtle.
    audio_scan = run(["ffmpeg", "-hide_banner", "-i", str(VIDEO), "-af", "volumedetect,silencedetect=noise=-48dB:d=5",
                     "-f", "null", "-"])
    mean_match = re.search(r"mean_volume:\s*(-?[\d.]+)\s*dB", audio_scan.stdout)
    max_match = re.search(r"max_volume:\s*(-?[\d.]+)\s*dB", audio_scan.stdout)
    if mean_match:
        mean_db = float(mean_match.group(1))
        record("audio is not effectively silent", mean_db > -38, f"mean {mean_db:.1f} dB")
    else:
        warn("Audio loudness could not be measured.")
    if max_match and float(max_match.group(1)) > -0.1:
        warn(f"Audio peak is close to clipping ({float(max_match.group(1)):.1f} dBFS).")
    silences = re.findall(r"silence_duration:\s*([\d.]+)", audio_scan.stdout)
    if silences:
        warn(f"Detected {len(silences)} silence segment(s) of at least 5 seconds.")
    black_scan = run(["ffmpeg", "-hide_banner", "-i", str(VIDEO), "-vf", "blackdetect=d=4:pix_th=0.10",
                      "-an", "-f", "null", "-"])
    black_segments = re.findall(r"black_start:([\d.]+)\s+black_end:([\d.]+)\s+black_duration:([\d.]+)", black_scan.stdout)
    if black_segments:
        warn(f"Detected {len(black_segments)} black segment(s) lasting at least 4 seconds.")

    failed = sum(c["status"] == "FAIL" for c in checks)
    return finish(checks, warnings, 1 if failed else 0)

def finish(checks: list[dict], warnings: list[str], exit_code: int) -> int:
    report = {
        "status": "PASS" if exit_code == 0 else "FAIL",
        "checks_passed": sum(c["status"] == "PASS" for c in checks),
        "checks_failed": sum(c["status"] == "FAIL" for c in checks),
        "warnings": warnings,
        "checks": checks,
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if "GITHUB_STEP_SUMMARY" in __import__("os").environ:
        summary = __import__("os").environ["GITHUB_STEP_SUMMARY"]
        with open(summary, "a", encoding="utf-8") as f:
            f.write("## Contrôle automatique de la vidéo\n\n")
            f.write(f"**Résultat : {report['status']}** — {report['checks_passed']} contrôles réussis, {report['checks_failed']} échec(s).\n\n")
            for c in checks:
                f.write(f"- {'✅' if c['status']=='PASS' else '❌'} **{c['check']}** — {c['detail']}\n")
            for w in warnings:
                f.write(f"- ⚠️ {w}\n")
    return exit_code

if __name__ == "__main__":
    sys.exit(main())
