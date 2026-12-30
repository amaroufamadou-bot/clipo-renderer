#!/usr/bin/env python3
"""Package a local render only after complete editorial and human release review."""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, shutil, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from wealth_factory.release_gate import validate_complete_release

REQUIRED = ("clipo-video.mp4", "metadata.json", "verification-report.json", "verification-contact-sheet.jpg")


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""): h.update(chunk)
    return h.hexdigest()


def report_allows_release(report: dict) -> bool:
    return report.get("status") == "PASS" and report.get("human_review_required") is True


def main() -> int:
    p = argparse.ArgumentParser(description="Approve an exact render after all 50 release checks.")
    p.add_argument("--work-dir", required=True, type=Path)
    p.add_argument("--brief", required=True, type=Path, help="Original source brief used for this render.")
    p.add_argument("--review-record", required=True, type=Path, help="Completed 50-point release-review JSON.")
    p.add_argument("--confirm-human-review", action="store_true")
    p.add_argument("--reviewer", required=True)
    a = p.parse_args()
    if not a.confirm_human_review: raise SystemExit("BLOCKED: full-video and contact-sheet review confirmation is required.")
    if not a.reviewer.strip(): raise SystemExit("BLOCKED: reviewer is required.")
    work, work_root = a.work_dir.resolve(), (ROOT / "work").resolve()
    if work_root not in work.parents or not work.is_dir(): raise SystemExit("Invalid work directory: it must be under work/.")
    missing = [x for x in REQUIRED if not (work / x).is_file()]
    if missing: raise SystemExit("BLOCKED: missing review files: " + ", ".join(missing))
    try:
        report = json.loads((work / "verification-report.json").read_text(encoding="utf-8"))
        brief = json.loads(a.brief.resolve().read_text(encoding="utf-8"))
        review = json.loads(a.review_record.resolve().read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError) as exc: raise SystemExit("BLOCKED: invalid QA, brief or review JSON: " + str(exc))
    if not isinstance(report, dict) or not report_allows_release(report): raise SystemExit("BLOCKED: technical QA is not PASS.")
    video_hash = digest(work / "clipo-video.mp4")
    if report.get("video_sha256") != video_hash: raise SystemExit("BLOCKED: QA report does not match this MP4.")
    if not isinstance(report.get("score"), (int, float)) or isinstance(report.get("score"), bool) or report["score"] < 78: raise SystemExit("BLOCKED: QA score is invalid or below 78.")
    if review.get("reviewer") != a.reviewer.strip(): raise SystemExit("BLOCKED: review reviewer must match --reviewer.")
    blockers = validate_complete_release(brief, review, video_hash)
    if blockers: raise SystemExit("BLOCKED: mandatory release clearance incomplete:\\n- " + "\\n- ".join(blockers))
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    release = ROOT / "releases" / work.name
    if release.exists(): raise SystemExit("BLOCKED: release package already exists.")
    release.mkdir(parents=True, exist_ok=False)
    copied = []
    for name in ("clipo-video.mp4", "subtitles.srt", "metadata.json", "verification-report.json", "verification-contact-sheet.jpg", "credits.txt"):
        source = work / name
        if source.is_file(): shutil.copy2(source, release / name); copied.append(name)
    shutil.copy2(a.brief.resolve(), release / "source-brief.json")
    shutil.copy2(a.review_record.resolve(), release / "release-review.json")
    copied.extend(["source-brief.json", "release-review.json"])
    brief_hash = digest(release / "source-brief.json")
    metadata_hash = digest(release / "metadata.json") if (release / "metadata.json").is_file() else ""
    human = {"approved": True, "reviewer": a.reviewer.strip(), "reviewed_at": now, "video_sha256": video_hash, "source_brief_sha256": brief_hash, "metadata_sha256": metadata_hash, "release_review": review, "confirmation": "Full video, audio, contact sheet and all 50 release checks reviewed."}
    (release / "human-review.json").write_text(json.dumps(human, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    approval = {"technical_qa": report.get("status"), "score": report.get("score"), "video_sha256": video_hash, "source_brief_sha256": brief_hash, "metadata_sha256": metadata_hash, "reviewer": a.reviewer.strip(), "reviewed_at": now, "copied_files": copied, "publication": "NOT PUBLISHED — upload remains a separate explicit action"}
    (release / "approval.json").write_text(json.dumps(approval, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"RELEASE PACKAGE READY (not published): {release}")
    return 0


if __name__ == "__main__": raise SystemExit(main())
