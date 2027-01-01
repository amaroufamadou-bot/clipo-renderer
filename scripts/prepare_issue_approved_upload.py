#!/usr/bin/env python3
"""Build a release package only from a fully cleared 50-point human review."""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, re, shutil, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from wealth_factory.release_gate import validate_complete_release


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""): h.update(chunk)
    return h.hexdigest()


def marker_value(body: str, marker: str) -> str:
    start = body.find(marker)
    if start < 0: raise ValueError("Missing canonical marker " + marker)
    start += len(marker)
    ends = [x for x in (body.find(" -->", start), body.find("\n-->", start)) if x >= 0]
    if not ends: raise ValueError("Malformed canonical marker " + marker)
    end = min(ends)
    return body[start:end].strip()


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--event", type=Path, required=True)
    p.add_argument("--artifact-root", type=Path, required=True)
    p.add_argument("--release-root", type=Path, required=True)
    p.add_argument("--reviewer", required=True)
    a = p.parse_args()
    event = json.loads(a.event.read_text(encoding="utf-8"))
    issue, label = event.get("issue", {}), event.get("label", {})
    if label.get("name") not in {"youtube-private-approved", "wealth-factory-app-approved"}: raise SystemExit("BLOCKED: required human approval label missing.")
    if issue.get("state") != "open" or not str(issue.get("title", "")).startswith("Human review required:"): raise SystemExit("BLOCKED: not an open Wealth Factory review issue.")
    sender = event.get("sender", {})
    if sender.get("type") == "Bot" or sender.get("login") != a.reviewer or not a.reviewer.strip(): raise SystemExit("BLOCKED: approval must be applied by the named human reviewer.")
    body = str(issue.get("body", ""))
    run_id = marker_value(body, "<!-- wf-run-id:")
    artifact = marker_value(body, "<!-- wf-artifact:")
    made_for_kids = marker_value(body, "<!-- wf-made-for-kids:")
    synthetic = marker_value(body, "<!-- wf-contains-synthetic-media:")
    try: review = json.loads(marker_value(body, "<!-- wf-release-review-json:"))
    except json.JSONDecodeError as exc: raise SystemExit("BLOCKED: complete wf-release-review-json is invalid: " + str(exc))
    if made_for_kids not in ("true", "false"): raise SystemExit("BLOCKED: explicit made-for-kids classification is required.")
    if synthetic not in ("true", "false"): raise SystemExit("BLOCKED: explicit synthetic-media classification is required.")
    if not run_id.isdigit() or not re.fullmatch(r"wealth-factory-[0-9]+-[0-9]+", artifact): raise SystemExit("BLOCKED: invalid production run or exact artifact reference.")
    if not isinstance(review, dict) or review.get("reviewer") != a.reviewer: raise SystemExit("BLOCKED: review JSON reviewer must match the approving GitHub account.")

    root = a.artifact_root.resolve()
    videos, briefs = list(root.rglob("clipo-video.mp4")), list(root.rglob("source-brief.json"))
    if len(videos) != 1 or len(briefs) != 1: raise SystemExit(f"BLOCKED: expected exactly one MP4 and source brief; found {len(videos)} and {len(briefs)}.")
    source = videos[0].parent

    required = ("metadata.json", "verification-report.json", "verification-contact-sheet.jpg")
    missing = [x for x in required if not (source / x).is_file()]
    if missing: raise SystemExit("BLOCKED: artifact incomplete: " + ", ".join(missing))
    qa = json.loads((source / "verification-report.json").read_text(encoding="utf-8"))
    brief = json.loads(briefs[0].read_text(encoding="utf-8"))
    video, video_hash = source / "clipo-video.mp4", digest(source / "clipo-video.mp4")
    if qa.get("status") != "PASS" or not isinstance(qa.get("score"), (int, float)) or isinstance(qa.get("score"), bool) or qa["score"] < 78: raise SystemExit("BLOCKED: technical QA did not PASS threshold.")
    if qa.get("video_sha256") != video_hash: raise SystemExit("BLOCKED: QA report does not match artifact MP4.")
    blockers = validate_complete_release(brief, review, video_hash)
    if blockers: raise SystemExit("BLOCKED: mandatory release clearance incomplete:\\n- " + "\\n- ".join(blockers))

    metadata = json.loads((source / "metadata.json").read_text(encoding="utf-8"))
    metadata["made_for_kids"], metadata["contains_synthetic_media"] = made_for_kids == "true", synthetic == "true"
    if not str(metadata.get("title", "")).strip(): raise SystemExit("BLOCKED: video title missing.")
    dest_root = a.release_root.resolve()
    dest_root.mkdir(parents=True, exist_ok=True)
    dest = dest_root / ("issue-" + str(issue.get("number", "")))
    if dest.exists(): raise SystemExit("BLOCKED: release package already exists.")
    dest.mkdir()
    for name in ("clipo-video.mp4",) + required + ("subtitles.srt", "credits.txt"):
        if (source / name).is_file(): shutil.copy2(source / name, dest / name)
    shutil.copy2(briefs[0], dest / "source-brief.json")
    (dest / "release-review.json").write_text(json.dumps(review, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    metadata_path = dest / "metadata.json"
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    metadata_hash, brief_hash = digest(metadata_path), digest(dest / "source-brief.json")
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    (dest / "human-review.json").write_text(json.dumps({
        "approved": True, "reviewer": a.reviewer, "reviewed_at": review["reviewed_at"],
        "video_sha256": video_hash, "source_brief_sha256": brief_hash, "metadata_sha256": metadata_hash,
        "release_review": review, "confirmation": "Exact MP4 reviewed; all 50 release checklist items completed."
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (dest / "approval.json").write_text(json.dumps({
        "technical_qa": "PASS", "score": qa["score"], "video_sha256": video_hash,
        "source_brief_sha256": brief_hash, "metadata_sha256": metadata_hash, "reviewer": a.reviewer,
        "reviewed_at": now, "approved_via": "human GitHub issue label", "source_run_id": run_id, "source_artifact": artifact
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"release_path": str(dest), "video_sha256": video_hash, "source_run_id": run_id, "artifact": artifact}, indent=2))
    return 0


if __name__ == "__main__": raise SystemExit(main())
