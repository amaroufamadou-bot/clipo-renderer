#!/usr/bin/env python3
"""Run one human-approved long-form series job; never publish it."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from scripts.clipo_series import (
    claim_next_render_job, complete_render_job, fail_render_job, get_render_job_context,
)


def run_once(db_path: Path, worker_id: str, output_root: Path,
             visual_style: str = "editorial", voice_direction: str = "documentary",
             lease_seconds: int = 900) -> dict:
    job = claim_next_render_job(db_path, worker_id, lease_seconds)
    if not job:
        return {"status": "IDLE", "worker_id": worker_id}
    context = get_render_job_context(db_path, job["project_id"], job["id"])
    project_key = hashlib.sha256(job["project_id"].encode("utf-8")).hexdigest()[:16]
    output = output_root / project_key / job["id"]
    output.mkdir(parents=True, exist_ok=True)
    script_path = output / "approved-script.md"
    script_text = context["script_text"]
    actual_hash = hashlib.sha256(script_text.encode("utf-8")).hexdigest()
    if actual_hash != context["script_sha256"]:
        failed = fail_render_job(db_path, job["project_id"], job["id"], job["lease_token"],
                                 "Attached script checksum mismatch.")
        return {"status": failed["status"], "job_id": job["id"],
                "error": "Attached script checksum mismatch.", "publication_status": "NOT_PUBLISHED"}
    script_path.write_text(script_text, encoding="utf-8")
    try:
        if context["format"] != "LONG":
            raise ValueError("The series worker currently renders LONG episodes only.")
        from scripts.clipo_longform import render
        metadata = render(context["title"], script_path, output, None, visual_style, voice_direction)
        video_path = output / "clipo-longform.mp4"
        if not video_path.is_file() or video_path.stat().st_size <= 0:
            raise RuntimeError("Long-form renderer returned without a non-empty MP4.")
        completed = complete_render_job(
            db_path, job["project_id"], job["id"], job["lease_token"], str(video_path)
        )
        return {
            "status": "RENDERED_PENDING_REVIEW",
            "job_id": job["id"],
            "project_id": job["project_id"],
            "artifact_path": str(video_path),
            "metadata": metadata,
            "publication_status": "NOT_PUBLISHED",
            "job": completed,
        }
    except Exception as exc:
        failed = fail_render_job(
            db_path, job["project_id"], job["id"], job["lease_token"],
            f"{type(exc).__name__}: {exc}",
        )
        return {
            "status": failed["status"],
            "job_id": job["id"],
            "project_id": job["project_id"],
            "error": str(exc),
            "attempts": failed["attempts"],
            "publication_status": "NOT_PUBLISHED",
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("clipo-series.sqlite3"))
    parser.add_argument("--worker-id", required=True)
    parser.add_argument("--output-root", type=Path, default=Path("output/series"))
    parser.add_argument("--lease-seconds", type=int, default=900)
    parser.add_argument("--style", choices=("editorial", "illustration", "archive", "storytelling", "minimal"), default="editorial")
    parser.add_argument("--voice-direction", choices=("documentary", "pedagogical", "dynamic", "neutral"), default="documentary")
    args = parser.parse_args()
    result = run_once(args.db, args.worker_id, args.output_root, args.style, args.voice_direction, args.lease_seconds)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] in {"IDLE", "RENDERED_PENDING_REVIEW", "QUEUED"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
