#!/usr/bin/env python3
"""Package a local render only after an operator has watched it in full."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
def report_allows_release(report: dict) -> bool:
    """Require technical PASS while retaining a mandatory human approval step."""
    return report.get("status") == "PASS" and report.get("human_review_required") is True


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
    parser.add_argument("--reviewer", required=True,
                        help="Name or role of the person who completed the full review.")
    args = parser.parse_args()

    if not args.confirm_human_review:
        raise SystemExit("BLOCKED: watch the complete MP4 and inspect the contact sheet, then pass --confirm-human-review.")
    if not args.reviewer.strip():
        raise SystemExit("BLOCKED: --reviewer must identify the human reviewer.")

    work = args.work_dir.resolve()
    work_root = (ROOT / "work").resolve()
    if work_root not in work.parents or not work.is_dir():
        raise SystemExit("Invalid work directory. It must be an existing subdirectory of this repository's work/ folder.")

    missing = [name for name in REQUIRED if not (work / name).is_file()]
    if missing:
        raise SystemExit("BLOCKED: required review files are missing: " + ", ".join(missing))

    try:
        report = json.loads((work / "verification-report.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError) as exc:
        raise SystemExit("BLOCKED: QA report is missing or invalid: " + str(exc))
    if not isinstance(report, dict) or not report_allows_release(report):
        status = report.get("status") if isinstance(report, dict) else "invalid"
        raise SystemExit("BLOCKED: QA report is not eligible for release (status=" + repr(status) + ").")

    digest = hashlib.sha256()
    with (work / "clipo-video.mp4").open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    video_hash = digest.hexdigest()
    if report.get("video_sha256") != video_hash:
        raise SystemExit("BLOCKED: QA report does not match this MP4. Re-run automated QA.")
    if not isinstance(report.get("score"), (int, float)) or isinstance(report.get("score"), bool) or report["score"] < 78:
        raise SystemExit("BLOCKED: QA score is invalid or below the 78-point release threshold.")

    reviewed_at = dt.datetime.now(dt.timezone.utc).isoformat()
    human_review = {
        "approved": True,
        "reviewer": args.reviewer.strip(),
        "reviewed_at": reviewed_at,
        "video_sha256": video_hash,
        "confirmation": "Reviewer confirms full-video playback and contact-sheet inspection.",
    }
    (work / "human-review.json").write_text(json.dumps(human_review, indent=2) + "\\n", encoding="utf-8")

    release = ROOT / "releases" / work.name
    if release.exists():
        raise SystemExit("BLOCKED: a release package with this name already exists. Archive it manually before creating a replacement.")
    release.mkdir(parents=True, exist_ok=False)
    copied = []
    for name in ("clipo-video.mp4", "subtitles.srt", "metadata.json",
                 "verification-report.json", "verification-contact-sheet.jpg", "credits.txt", "human-review.json"):
        source = work / name
        if source.is_file():
            shutil.copy2(source, release / name)
            copied.append(name)

    approval = {
        "technical_qa": report.get("status"),
        "score": report.get("score"),
        "video_sha256": video_hash,
        "reviewer": args.reviewer.strip(),
        "reviewed_at": reviewed_at,
        "human_review": "operator confirmed full-video and contact-sheet review",
        "copied_files": copied,
        "publication": "NOT PUBLISHED — upload remains a separate explicit action",
    }
    (release / "approval.json").write_text(json.dumps(approval, indent=2), encoding="utf-8")
    print(f"RELEASE PACKAGE READY (not published): {release}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
