#!/usr/bin/env python3
"""Package a local render only after an operator has watched it in full."""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = (
    "clipo-video.mp4",
    "verification-report.json",
    "verification-contact-sheet.jpg",
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Approve a technically passing video after full human review.")
    parser.add_argument("--work-dir", required=True, type=Path,
                        help="Existing folder under work/ containing the rendered MP4 and QA report.")
    parser.add_argument("--confirm-human-review", action="store_true",
                        help="Confirm that you watched the complete MP4 and inspected its contact sheet.")
    args = parser.parse_args()

    if not args.confirm_human_review:
        raise SystemExit("BLOCKED: watch the complete MP4 and inspect the contact sheet, then pass --confirm-human-review.")

    work = args.work_dir.resolve()
    work_root = (ROOT / "work").resolve()
    if work_root not in work.parents or not work.is_dir():
        raise SystemExit("Invalid work directory. It must be an existing subdirectory of this repository's work/ folder.")

    missing = [name for name in REQUIRED if not (work / name).is_file()]
    if missing:
        raise SystemExit("BLOCKED: required review files are missing: " + ", ".join(missing))

    report = json.loads((work / "verification-report.json").read_text(encoding="utf-8"))
    if report.get("status") != "PASS":
        raise SystemExit(f"BLOCKED: technical QA status is {report.get('status')!r}, not PASS.")
    if report.get("human_review_required") is False:
        raise SystemExit("BLOCKED: unexpected QA report configuration; human review flag is not set.")

    release = ROOT / "releases" / work.name
    release.mkdir(parents=True, exist_ok=True)
    copied = []
    for name in ("clipo-video.mp4", "subtitles.srt", "metadata.json",
                 "verification-report.json", "verification-contact-sheet.jpg", "credits.txt"):
        source = work / name
        if source.is_file():
            shutil.copy2(source, release / name)
            copied.append(name)

    approval = {
        "technical_qa": report.get("status"),
        "score": report.get("score"),
        "human_review": "operator confirmed full-video and contact-sheet review",
        "copied_files": copied,
        "publication": "NOT PUBLISHED — upload remains a separate explicit action",
    }
    (release / "approval.json").write_text(json.dumps(approval, indent=2), encoding="utf-8")
    print(f"RELEASE PACKAGE READY (not published): {release}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
