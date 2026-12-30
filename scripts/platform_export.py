#!/usr/bin/env python3
"""Create review-ready, platform-specific export packages without uploading anything."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

PLATFORMS = {
    "youtube_shorts": {
        "display_name": "YouTube Shorts",
        "caption_file": "description.txt",
        "metadata_file": "youtube-shorts.json",
        "guidance": "Vertical short-form package. Confirm current title, description, disclosure and music rules in YouTube Studio before upload.",
    },
    "tiktok": {
        "display_name": "TikTok",
        "caption_file": "caption.txt",
        "metadata_file": "tiktok.json",
        "guidance": "Vertical short-form package. Review current caption, commercial-content disclosure, music and account requirements in TikTok before upload.",
    },
    "instagram_reels": {
        "display_name": "Instagram Reels",
        "caption_file": "caption.txt",
        "metadata_file": "instagram-reels.json",
        "guidance": "Vertical Reels package. Review current caption, branded-content disclosure, audio and account requirements in Instagram before upload.",
    },
    "facebook_reels": {
        "display_name": "Facebook Reels",
        "caption_file": "caption.txt",
        "metadata_file": "facebook-reels.json",
        "guidance": "Vertical Reels handoff. Confirm current duration, music, disclosure and account eligibility requirements in Meta before upload.",
    },
    "pinterest_video": {
        "display_name": "Pinterest video",
        "caption_file": "description.txt",
        "metadata_file": "pinterest-video.json",
        "guidance": "Vertical video Pin handoff. Review title, description, destination link, aspect ratio and current account requirements in Pinterest before upload.",
    },
    "snapchat_spotlight": {
        "display_name": "Snapchat Spotlight",
        "caption_file": "caption.txt",
        "metadata_file": "snapchat-spotlight.json",
        "guidance": "Vertical Spotlight handoff. Review current content, music, rights, disclosure and account requirements in Snapchat before upload.",
    },
    "linkedin_video": {
        "display_name": "LinkedIn video",
        "caption_file": "post.txt",
        "metadata_file": "linkedin-video.json",
        "guidance": "Professional video post handoff. Review audience, caption, aspect ratio, accessibility and current account requirements in LinkedIn before upload.",
    },
}

LANDSCAPE_PLATFORMS = {
    "youtube_video": {
        "display_name": "YouTube — vidéo standard",
        "caption_file": "description.txt",
        "metadata_file": "youtube-video.json",
        "guidance": "Horizontal long-form package. Verify title, chapters, thumbnail, disclosure and music rights in YouTube Studio before upload.",
    },
    "facebook_video": {
        "display_name": "Facebook — vidéo paysage",
        "caption_file": "description.txt",
        "metadata_file": "facebook-video.json",
        "guidance": "Horizontal feed-video handoff. Review current duration, aspect ratio, rights and account requirements in Meta before upload.",
    },
    "linkedin_video": {
        "display_name": "LinkedIn — vidéo paysage",
        "caption_file": "post.txt",
        "metadata_file": "linkedin-video.json",
        "guidance": "Horizontal professional video post handoff. Review audience, caption, accessibility and current account requirements in LinkedIn before upload.",
    },
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def probe_video(path: Path) -> dict:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate",
         "-of", "json", str(path)],
        text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
    )
    if result.returncode:
        raise ValueError("ffprobe could not inspect the video: " + result.stderr[-500:])
    data = json.loads(result.stdout)
    video = next((stream for stream in data.get("streams", []) if stream.get("codec_type") == "video"), None)
    audio = next((stream for stream in data.get("streams", []) if stream.get("codec_type") == "audio"), None)
    if not video or not audio:
        raise ValueError("The MP4 must contain both video and audio streams.")
    duration = float(data.get("format", {}).get("duration", 0))
    if duration <= 0:
        raise ValueError("Video duration is missing or invalid.")
    return {
        "duration_seconds": round(duration, 3),
        "width": int(video.get("width", 0)),
        "height": int(video.get("height", 0)),
        "video_codec": video.get("codec_name"),
        "audio_codec": audio.get("codec_name"),
        "frame_rate": video.get("r_frame_rate"),
    }


def validate_srt(path: Path) -> dict:
    """Reject empty/non-SRT payloads before copying captions into delivery packages."""
    try:
        content = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Subtitles must be valid UTF-8 SRT text.") from exc
    if not content.strip():
        raise ValueError("Subtitle file is empty.")
    cue_pattern = re.compile(
        r"(?m)^\s*\d+\s*\r?\n"
        r"\s*\d{2}:\d{2}:\d{2},\d{3}\s*-->\s*"
        r"\d{2}:\d{2}:\d{2},\d{3}[^\r\n]*\r?\n"
        r"(?=\s*\S)"
    )
    cues = list(cue_pattern.finditer(content))
    if not cues:
        raise ValueError("Subtitle file contains no valid SRT cue with a time range.")
    return {"subtitle_cue_count": len(cues), "subtitle_sha256": sha256(path)}


def validate_inputs(video: Path, subtitles: Path, title: str, caption: str, hashtags: list[str], output: Path, aspect: str = "portrait") -> dict:
    if not video.is_file() or video.suffix.lower() != ".mp4":
        raise ValueError("A valid source MP4 is required.")
    if not subtitles.is_file() or subtitles.suffix.lower() != ".srt":
        raise ValueError("A valid SRT subtitle file is required.")
    if not title.strip() or not caption.strip():
        raise ValueError("Title and caption must not be empty.")
    subtitle_info = validate_srt(subtitles)
    if len(title.strip()) > 100:
        raise ValueError("Title must be 100 characters or fewer.")
    clean_tags = []
    for tag in hashtags:
        value = tag.strip().lstrip("#")
        if not value or not re.fullmatch(r"[\wÀ-ÿ]+", value):
            raise ValueError("Hashtags must contain only letters, digits or underscores.")
        if value.lower() not in {x.lower() for x in clean_tags}:
            clean_tags.append(value)
    if len(clean_tags) > 10:
        raise ValueError("Use no more than 10 hashtags in this shared package.")
    output = output.resolve()
    if output == video.resolve() or video.resolve() in output.parents:
        raise ValueError("Output directory cannot overwrite or contain the source video.")
    if output.exists() and any(output.iterdir()):
        raise ValueError("Output directory must be empty; existing export packages are never overwritten.")
    if aspect not in {"portrait", "landscape"}:
        raise ValueError("Aspect must be portrait or landscape.")
    info = probe_video(video)
    if aspect == "portrait":
        if info["width"] < 720 or info["height"] < 1280 or info["height"] <= info["width"]:
            raise ValueError("Video must be portrait and at least 720×1280.")
    elif info["width"] < 1280 or info["height"] < 720 or info["width"] <= info["height"]:
        raise ValueError("Video must be landscape and at least 1280×720.")
    if info["video_codec"] != "h264":
        raise ValueError("Video must use H.264 for this compatibility-first export preset.")
    return {**info, **subtitle_info, "hashtags": clean_tags, "aspect": aspect}


def build_package(video: Path, subtitles: Path, output: Path, title: str, caption: str,
                  hashtags: list[str], disclosure: str = "", aspect: str = "portrait") -> dict:
    info = validate_inputs(video, subtitles, title, caption, hashtags, output, aspect)
    output.mkdir(parents=True, exist_ok=True)
    video_hash = sha256(video)
    caption_text = caption.strip()
    tags_text = " ".join("#" + tag for tag in info["hashtags"])
    packages = {}
    selected_platforms = PLATFORMS if aspect == "portrait" else LANDSCAPE_PLATFORMS
    for key, spec in selected_platforms.items():
        folder = output / key
        folder.mkdir()
        shutil.copy2(video, folder / "video.mp4")
        shutil.copy2(subtitles, folder / "captions.srt")
        platform_caption = caption_text
        if tags_text:
            platform_caption += "\n\n" + tags_text
        if disclosure.strip():
            platform_caption += "\n\n" + disclosure.strip()
        (folder / spec["caption_file"]).write_text(platform_caption + "\n", encoding="utf-8")
        metadata = {
            "platform": key,
            "display_name": spec["display_name"],
            "title": title.strip(),
            "caption": platform_caption,
            "hashtags": info["hashtags"],
            "disclosure": disclosure.strip() or None,
            "video_file": "video.mp4",
            "subtitles_file": "captions.srt",
            "video_sha256": video_hash,
            "subtitles_sha256": info["subtitle_sha256"],
            "subtitle_cue_count": info["subtitle_cue_count"],
            "technical_profile": info,
            "guidance": spec["guidance"],
            "upload_status": "NOT_UPLOADED",
            "human_review_required": True,
        }
        (folder / spec["metadata_file"]).write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        packages[key] = {"directory": key, "metadata": spec["metadata_file"], "caption": spec["caption_file"]}
    manifest = {
        "created_for_review": True,
        "upload_status": "NOT_UPLOADED",
        "source_video_sha256": video_hash,
        "source_subtitles_sha256": info["subtitle_sha256"],
        "subtitle_cue_count": info["subtitle_cue_count"],
        "technical_profile": info,
        "platforms": packages,
        "human_review_required": True,
        "note": "This tool only creates local export packages. It does not authenticate, upload, schedule or publish.",
    }
    (output / "export-manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", required=True, type=Path)
    parser.add_argument("--subtitles", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--title", required=True)
    parser.add_argument("--caption", required=True)
    parser.add_argument("--hashtag", action="append", default=[])
    parser.add_argument("--disclosure", default="", help="Optional disclosure text reviewed by a human.")
    parser.add_argument("--aspect", choices=("portrait", "landscape"), default="portrait",
                        help="Choose the matching short-form or horizontal long-form delivery profile.")
    args = parser.parse_args()
    try:
        manifest = build_package(args.video, args.subtitles, args.output, args.title, args.caption, args.hashtag, args.disclosure, args.aspect)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise SystemExit("EXPORT BLOCKED: " + str(exc))
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    print("Packages created for review only. Nothing was uploaded or published.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
