#!/usr/bin/env python3
"""Clipo command-line interface for long-form rendering, packaging and cloud submission."""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def submit_longform(api_url: str, title: str, script: str, voice_direction: str = "documentary", visual_style: str = "editorial") -> dict:
    token = os.environ.get("CLIPO_ACCESS_TOKEN", "").strip()
    workspace = os.environ.get("CLIPO_WORKSPACE_ID", "").strip()
    project = os.environ.get("CLIPO_PROJECT_ID", "").strip()
    if not token or not workspace or not project:
        raise ValueError("Set CLIPO_ACCESS_TOKEN, CLIPO_WORKSPACE_ID and CLIPO_PROJECT_ID in the environment.")
    payload = json.dumps({"workspaceId": workspace, "projectId": project, "title": title, "script": script, "voiceDirection": voice_direction, "visualStyle": visual_style}).encode("utf-8")
    request = urllib.request.Request(api_url, data=payload, method="POST", headers={
        "Authorization": "Bearer " + token,
        "Content-Type": "application/json",
        "Accept": "application/json",
    })
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
            if response.status not in (200, 202):
                raise ValueError("Clipo API rejected the request: " + json.dumps(result, ensure_ascii=False))
            return result
    except urllib.error.HTTPError as exc:
        detail = exc.read(2000).decode("utf-8", errors="replace")
        raise ValueError(f"Clipo API returned HTTP {exc.code}: {detail}") from exc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    longform = commands.add_parser("render-longform", help="Render a local 3–10 minute 16:9 MP4.")
    longform.add_argument("--title", required=True)
    longform.add_argument("--script", required=True, type=Path)
    longform.add_argument("--output", type=Path, default=Path("longform-output"))
    longform.add_argument("--music", type=Path)
    longform.add_argument("--style", choices=("editorial", "illustration", "archive", "storytelling", "minimal"), default="editorial")
    longform.add_argument("--voice-direction", choices=("documentary", "pedagogical", "dynamic", "neutral"), default="documentary")

    package = commands.add_parser("package", help="Create review-only platform export packages.")
    package.add_argument("--video", required=True, type=Path)
    package.add_argument("--subtitles", required=True, type=Path)
    package.add_argument("--output", required=True, type=Path)
    package.add_argument("--title", required=True)
    package.add_argument("--caption", required=True)
    package.add_argument("--hashtag", action="append", default=[])
    package.add_argument("--disclosure", default="")
    package.add_argument("--aspect", choices=("portrait", "landscape"), default="portrait")

    series = commands.add_parser("plan-series", help="Create a review-first recurring series calendar.")
    series.add_argument("--db", type=Path, default=Path("clipo-series.sqlite3"))
    series.add_argument("--series", required=True)
    series.add_argument("--project-id", required=True)
    series.add_argument("--topics-file", required=True, type=Path)
    series.add_argument("--start-date", required=True)
    series.add_argument("--cadence-days", type=int, default=2)
    series.add_argument("--format", choices=("short", "long"), default="short")
    series.add_argument("--ics-output", type=Path)

    release_prepare = commands.add_parser("release-prepare", help="Create a technical QA release package (not approved).")
    release_prepare.add_argument("--video", required=True, type=Path)
    release_prepare.add_argument("--subtitles", required=True, type=Path)
    release_prepare.add_argument("--metadata", required=True, type=Path)
    release_prepare.add_argument("--output", required=True, type=Path)

    release_approve = commands.add_parser("release-approve", help="Record an explicit five-part human release review.")
    release_approve.add_argument("--release-dir", required=True, type=Path)
    release_approve.add_argument("--reviewer", required=True)
    release_approve.add_argument("--confirmation", required=True)
    for check in ("video", "audio", "subtitles", "rights", "facts"):
        release_approve.add_argument("--review-" + check, action="store_true")

    release_upload = commands.add_parser("release-upload-private", help="Upload an approved release to YouTube as PRIVATE only.")
    release_upload.add_argument("--release-dir", required=True, type=Path)

    submit = commands.add_parser("submit-longform", help="Submit a script to the authenticated Clipo cloud API.")
    submit.add_argument("--api-url", required=True)
    submit.add_argument("--title", required=True)
    submit.add_argument("--script", required=True, type=Path)
    submit.add_argument("--voice-direction", choices=("documentary", "pedagogical", "dynamic", "neutral"), default="documentary")
    submit.add_argument("--visual-style", choices=("editorial", "illustration", "archive", "storytelling", "minimal"), default="editorial")

    args = parser.parse_args()
    try:
        if args.command == "render-longform":
            from scripts.clipo_longform import render
            result = render(args.title, args.script, args.output, args.music, args.style, args.voice_direction)
        elif args.command == "package":
            from scripts.platform_export import build_package
            result = build_package(args.video, args.subtitles, args.output, args.title, args.caption,
                                   args.hashtag, args.disclosure, args.aspect)
        elif args.command == "plan-series":
            from scripts.clipo_series import plan_series, export_ical
            topics = [line.strip() for line in args.topics_file.read_text(encoding="utf-8-sig").splitlines()
                      if line.strip() and not line.lstrip().startswith("#")]
            result = plan_series(args.db, args.series, args.project_id, topics,
                                 args.start_date, args.cadence_days, args.format)
            if args.ics_output:
                args.ics_output.parent.mkdir(parents=True, exist_ok=True)
                args.ics_output.write_text(export_ical(result), encoding="utf-8")
        elif args.command == "release-prepare":
            from scripts.clipo_release import prepare_release
            result = prepare_release(args.video, args.subtitles, args.metadata, args.output)
        elif args.command == "release-approve":
            from scripts.clipo_release import approve_release
            checks = {name: bool(getattr(args, "review_" + name)) for name in ("video", "audio", "subtitles", "rights", "facts")}
            result = approve_release(args.release_dir, args.reviewer, args.confirmation, checks)
        elif args.command == "release-upload-private":
            from scripts.clipo_release import upload_youtube_private
            result = upload_youtube_private(args.release_dir)
        else:
            result = submit_longform(args.api_url, args.title, args.script.read_text(encoding="utf-8-sig"), args.voice_direction, args.visual_style)
    except (OSError, ValueError, RuntimeError) as exc:
        raise SystemExit("CLIPO BLOCKED: " + str(exc)) from exc
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
