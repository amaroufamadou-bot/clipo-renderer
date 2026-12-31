#!/usr/bin/env python3
"""Clipo's fail-closed private release gate and YouTube-private upload adapter."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def probe(video: Path) -> dict:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,codec_name,width,height",
         "-of", "json", str(video)], capture_output=True, text=True, check=True
    )
    data = json.loads(result.stdout)
    video_stream = next((x for x in data.get("streams", []) if x.get("codec_type") == "video"), None)
    audio_stream = next((x for x in data.get("streams", []) if x.get("codec_type") == "audio"), None)
    if not video_stream or not audio_stream:
        raise ValueError("MP4 must contain both video and audio streams.")
    duration = float(data["format"]["duration"])
    width, height = int(video_stream["width"]), int(video_stream["height"])
    if not 1 <= duration <= 1800:
        raise ValueError("Release duration must be between 1 second and 30 minutes.")
    if (width, height) not in {(1080, 1920), (1920, 1080)}:
        raise ValueError("Release resolution must be 1080x1920 or 1920x1080.")
    if video_stream.get("codec_name") != "h264" or audio_stream.get("codec_name") != "aac":
        raise ValueError("Release codec profile must be H.264 video and AAC audio.")
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-f", "null", "-"],
                   capture_output=True, text=True, check=True)
    return {"duration_seconds": round(duration, 3), "width": width, "height": height,
            "video_codec": "h264", "audio_codec": "aac", "full_decode": True}


def verify_srt(path: Path, duration: float) -> dict:
    raw = path.read_text(encoding="utf-8-sig").strip()
    if not raw:
        raise ValueError("Subtitle file is empty.")
    blocks = re.split(r"\n\s*\n", raw)
    records = []
    def seconds(value: str) -> float:
        h, m, rest = value.split(":")
        sec, ms = rest.split(",")
        return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000
    for block in blocks:
        lines = [x.strip() for x in block.splitlines() if x.strip()]
        timing = next((x for x in lines if "-->" in x), None)
        if not timing:
            continue
        match = re.fullmatch(r"(\d{2}:\d{2}:\d{2},\d{3})\s+-->\s+(\d{2}:\d{2}:\d{2},\d{3})", timing)
        if not match:
            raise ValueError("Malformed SRT timing.")
        start, end = map(seconds, match.groups())
        text = " ".join(x for x in lines if x != timing and not x.isdigit())
        if not text or not 1 <= len(text.split()) <= 12 or not start < end <= duration + 0.25:
            raise ValueError("Subtitle cue is empty, oversized or outside the MP4.")
        records.append((start, end))
    if not records:
        raise ValueError("SRT contains no valid subtitle cues.")
    if any(records[i][0] > records[i + 1][0] or records[i][1] > records[i + 1][0] + 0.02 for i in range(len(records) - 1)):
        raise ValueError("Subtitle cues must be ordered and non-overlapping.")
    return {"cue_count": len(records), "ordered": True, "overlap_free": True}


def prepare_release(video: Path, subtitles: Path, metadata_path: Path, output: Path) -> dict:
    video, subtitles, metadata_path = video.resolve(), subtitles.resolve(), metadata_path.resolve()
    if not all(x.is_file() for x in (video, subtitles, metadata_path)):
        raise ValueError("MP4, SRT and metadata JSON must all exist.")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8-sig"))
    if not isinstance(metadata, dict) or not str(metadata.get("title", "")).strip():
        raise ValueError("Metadata must include a non-empty title.")
    if not isinstance(metadata.get("made_for_kids"), bool):
        raise ValueError("Metadata must explicitly classify made_for_kids as true or false.")
    if not isinstance(metadata.get("contains_synthetic_media"), bool):
        raise ValueError("Metadata must explicitly disclose contains_synthetic_media as true or false.")
    media = probe(video)
    subtitles_check = verify_srt(subtitles, media["duration_seconds"])
    output = output.resolve()
    if output.exists():
        raise ValueError("Release directory already exists; choose a new path.")
    output.mkdir(parents=True, exist_ok=False)
    import shutil
    shutil.copy2(video, output / "video.mp4")
    shutil.copy2(subtitles, output / "subtitles.srt")
    shutil.copy2(metadata_path, output / "metadata.json")
    report = {
        "status": "PASS", "human_review_required": True, "video_sha256": sha256(output / "video.mp4"),
        "metadata_sha256": sha256(output / "metadata.json"), "subtitles_sha256": sha256(output / "subtitles.srt"), "media": media, "subtitles": subtitles_check,
        "checks": ["video+audio streams", "H.264/AAC profile", "full decode", "resolution", "duration",
                   "ordered SRT", "metadata disclosures"], "publication_status": "NOT_PUBLISHED"
    }
    (output / "verification-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "approval.json").write_text(json.dumps({
        "approved": False, "reviewer": None, "reviewed_at": None, "privacy_status": "private",
        "video_sha256": report["video_sha256"], "metadata_sha256": report["metadata_sha256"], "subtitles_sha256": report["subtitles_sha256"],
        "review_checks": {"video": False, "audio": False, "subtitles": False, "rights": False, "facts": False}
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"release_dir": str(output), "verification": report, "approval_required": True}


def approve_release(release_dir: Path, reviewer: str, confirmation: str,
                    checks: dict[str, bool]) -> dict:
    release = release_dir.resolve()
    required = ("video.mp4", "subtitles.srt", "metadata.json", "verification-report.json", "approval.json")
    if not release.is_dir() or any(not (release / name).is_file() for name in required):
        raise ValueError("Release package is incomplete.")
    if confirmation != "I_REVIEWED_VIDEO_AUDIO_SUBTITLES_RIGHTS_AND_FACTS":
        raise ValueError("Explicit full release-review confirmation is required.")
    if not reviewer.strip():
        raise ValueError("Reviewer identity is required.")
    expected = {"video", "audio", "subtitles", "rights", "facts"}
    if set(checks) != expected or not all(checks.values()):
        raise ValueError("All five human review checks must be true.")
    report = json.loads((release / "verification-report.json").read_text(encoding="utf-8"))
    metadata = json.loads((release / "metadata.json").read_text(encoding="utf-8"))
    video_hash, metadata_hash = sha256(release / "video.mp4"), sha256(release / "metadata.json")
    subtitles_hash = sha256(release / "subtitles.srt")
    if report.get("status") != "PASS" or report.get("video_sha256") != video_hash or report.get("metadata_sha256") != metadata_hash:
        raise ValueError("Technical QA or file hashes do not match this release.")
    if not isinstance(metadata.get("made_for_kids"), bool) or not isinstance(metadata.get("contains_synthetic_media"), bool):
        raise ValueError("Required YouTube disclosure fields are missing.")
    approval = {
        "approved": True, "reviewer": reviewer.strip(), "reviewed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "privacy_status": "private", "video_sha256": video_hash, "metadata_sha256": metadata_hash, "subtitles_sha256": subtitles_hash,
        "review_checks": checks, "confirmation": confirmation, "publication_status": "NOT_UPLOADED"
    }
    (release / "approval.json").write_text(json.dumps(approval, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return approval


def validate_approval(release_dir: Path) -> tuple[dict, dict, Path]:
    release = release_dir.resolve()
    required = ("video.mp4", "subtitles.srt", "metadata.json", "verification-report.json", "approval.json")
    if not release.is_dir() or any(not (release / name).is_file() for name in required):
        raise ValueError("Release package is incomplete.")
    report = json.loads((release / "verification-report.json").read_text(encoding="utf-8"))
    approval = json.loads((release / "approval.json").read_text(encoding="utf-8"))
    metadata = json.loads((release / "metadata.json").read_text(encoding="utf-8"))
    video = release / "video.mp4"
    if report.get("status") != "PASS" or approval.get("approved") is not True:
        raise ValueError("Technical QA and explicit human approval are both required.")
    if approval.get("privacy_status") != "private":
        raise ValueError("Clipo release policy permits private uploads only.")
    if approval.get("video_sha256") != sha256(video) or report.get("video_sha256") != sha256(video):
        raise ValueError("MP4 SHA-256 mismatch; the approved video has changed.")
    if approval.get("metadata_sha256") != sha256(release / "metadata.json"):
        raise ValueError("Metadata SHA-256 mismatch; the approved metadata has changed.")
    if approval.get("subtitles_sha256") != sha256(release / "subtitles.srt") or report.get("subtitles_sha256") != sha256(release / "subtitles.srt"):
        raise ValueError("Subtitle SHA-256 mismatch; the approved subtitles have changed.")
    if set(approval.get("review_checks", {})) != {"video", "audio", "subtitles", "rights", "facts"} or not all(approval["review_checks"].values()):
        raise ValueError("All five human review checks are mandatory.")
    if not isinstance(metadata.get("made_for_kids"), bool) or not isinstance(metadata.get("contains_synthetic_media"), bool):
        raise ValueError("Required YouTube disclosure fields are missing.")
    return metadata, approval, video


def upload_youtube_private(release_dir: Path, youtube_client=None, media_factory=None) -> dict:
    metadata, approval, video = validate_approval(release_dir)
    if youtube_client is None:
        client_id = os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
        client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
        refresh = os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip()
        if not all((client_id, client_secret, refresh)):
            raise ValueError("Missing YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET or YOUTUBE_REFRESH_TOKEN secret.")
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
        credentials = Credentials(token=None, refresh_token=refresh, token_uri="https://oauth2.googleapis.com/token",
                                  client_id=client_id, client_secret=client_secret,
                                  scopes=["https://www.googleapis.com/auth/youtube.upload"])
        youtube_client = build("youtube", "v3", credentials=credentials, cache_discovery=False)
        media_factory = lambda path: MediaFileUpload(str(path), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    if media_factory is None:
        media_factory = lambda path: str(path)
    tags = metadata.get("tags", [])
    if not isinstance(tags, list):
        raise ValueError("Metadata tags must be a list of strings.")
    body = {
        "snippet": {"title": str(metadata["title"]).strip()[:100],
                    "description": str(metadata.get("description", "")).strip()[:5000],
                    "tags": [str(x)[:100] for x in tags[:20]],
                    "categoryId": str(metadata.get("category_id", "27")),
                    "defaultLanguage": str(metadata.get("default_language", "fr"))},
        "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": metadata["made_for_kids"],
                   "containsSyntheticMedia": metadata["contains_synthetic_media"]}
    }
    request = youtube_client.videos().insert(part="snippet,status", body=body, media_body=media_factory(video), notifySubscribers=False)
    response = None
    while response is None:
        _, response = request.next_chunk()
    status = response.get("status", {})
    if status.get("privacyStatus") != "private":
        raise ValueError("YouTube did not confirm private privacy status.")
    if status.get("selfDeclaredMadeForKids") is not metadata["made_for_kids"] or status.get("containsSyntheticMedia") is not metadata["contains_synthetic_media"]:
        raise ValueError("YouTube did not confirm the requested audience and synthetic-media disclosures.")
    receipt = {"youtube_video_id": response.get("id"), "privacy_status": "private",
               "uploaded_at": dt.datetime.now(dt.timezone.utc).isoformat(),
               "video_sha256": approval["video_sha256"], "publication_status": "UPLOADED_PRIVATE"}
    (Path(release_dir) / "upload-receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("prepare")
    prepare.add_argument("--video", required=True, type=Path)
    prepare.add_argument("--subtitles", required=True, type=Path)
    prepare.add_argument("--metadata", required=True, type=Path)
    prepare.add_argument("--output", required=True, type=Path)
    approve = sub.add_parser("approve")
    approve.add_argument("--release-dir", required=True, type=Path)
    approve.add_argument("--reviewer", required=True)
    approve.add_argument("--confirmation", required=True)
    for check in ("video", "audio", "subtitles", "rights", "facts"):
        approve.add_argument("--review-" + check, action="store_true")
    validate = sub.add_parser("validate")
    validate.add_argument("--release-dir", required=True, type=Path)
    upload = sub.add_parser("upload-youtube-private")
    upload.add_argument("--release-dir", required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            result = prepare_release(args.video, args.subtitles, args.metadata, args.output)
        elif args.command == "approve":
            checks = {name: bool(getattr(args, "review_" + name)) for name in ("video", "audio", "subtitles", "rights", "facts")}
            result = approve_release(args.release_dir, args.reviewer, args.confirmation, checks)
        elif args.command == "validate":
            metadata, approval, video = validate_approval(args.release_dir)
            result = {"valid": True, "title": metadata["title"], "privacy_status": approval["privacy_status"], "video": str(video)}
        else:
            result = upload_youtube_private(args.release_dir)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        raise SystemExit("CLIPO RELEASE BLOCKED: " + str(exc)) from exc
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
