#!/usr/bin/env python3
"""Convert a portrait render into a branded 16:9 YouTube long-form master."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

FILTER = (
    "[0:v]split=2[bg][fg];"
    "[bg]scale=1920:1080:force_original_aspect_ratio=increase,"
    "crop=1920:1080,boxblur=32:18,eq=brightness=0.10:contrast=1.02:saturation=1.08[background];"
    "[fg]scale=608:1080:force_original_aspect_ratio=decrease,eq=brightness=0.06:contrast=1.03:saturation=1.06[foreground];"
    "[background][foreground]overlay=(W-w)/2:(H-h)/2,"
    "drawbox=x=654:y=0:w=612:h=1080:color=0xE2B864@0.72:t=3,"
    "format=yuv420p[out]"
)


def format_video(video_path: Path) -> None:
    temp = video_path.with_name(video_path.stem + ".landscape.tmp.mp4")
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(video_path),
            "-filter_complex", FILTER,
            "-map", "[out]", "-map", "0:a:0",
            "-c:v", "libx264", "-preset", "fast", "-profile:v", "high", "-crf", "17",
            "-maxrate", "12M", "-bufsize", "24M",
            "-pix_fmt", "yuv420p", "-r", "30",
            "-c:a", "copy", "-movflags", "+faststart",
            str(temp),
        ],
        check=True,
    )
    if not temp.exists() or temp.stat().st_size == 0:
        raise RuntimeError("FFmpeg did not create the landscape MP4.")
    os.replace(temp, video_path)


def update_metadata(metadata_path: Path) -> dict:
    data = json.loads(metadata_path.read_text(encoding="utf-8"))
    data["resolution"] = "1920x1080"
    data["aspect_ratio"] = "16:9"
    data["format"] = "MP4 / H.264 + AAC — YouTube long-form landscape"
    character_style = os.environ.get("CLIPO_CHARACTER_STYLE", "student-hustler").strip().lower()
    character_label = "official Student Hustler mascot" if character_style == "student-hustler" else "storybook Pip character"
    data["visuals"] = (
        "Wealth Factory long-form landscape master: " + character_label +
        ", navy-and-gold finance identity, animated scenes, blurred contextual "
        "side-fill and centered portrait-safe composition."
    )
    data["long_form_layout"] = (
        "16:9 1920x1080 landscape canvas; 608px-wide centered original 9:16 "
        "composition with a softly blurred, darkened full-frame background."
    )
    metadata_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return data


def main() -> None:
    if len(sys.argv) != 4:
        raise SystemExit(
            "Usage: format_long_form.py VIDEO.mp4 METADATA.json THUMBNAIL.jpg"
        )
    video_path, metadata_path, thumbnail_path = map(Path, sys.argv[1:])
    format_video(video_path)
    data = update_metadata(metadata_path)
    # Rebuild the thumbnail from the final landscape master.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from render import create_thumbnail
    create_thumbnail(video_path, thumbnail_path, data.get("title", "Wealth Factory"))
    print("Long-form master formatted: 1920x1080 (16:9).")


if __name__ == "__main__":
    main()
