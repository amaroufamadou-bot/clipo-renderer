#!/usr/bin/env python3
"""Run the Wealth Factory renderer and QA locally, without GitHub Actions or paid APIs."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:48] or "wealth-factory-video"


def qa_is_approved(report: dict, exit_code: int, video_path: Path | None = None) -> bool:
    """Only a valid PASS report for this exact MP4 may proceed."""
    if exit_code != 0 or not isinstance(report, dict) or report.get("status") != "PASS":
        return False
    score = report.get("score")
    threshold = report.get("minimum_publish_score", 78)
    if (isinstance(score, bool) or not isinstance(score, (int, float))
            or isinstance(threshold, bool) or not isinstance(threshold, (int, float))
            or score < threshold or not 0 <= threshold <= 100):
        return False
    video_hash = report.get("video_sha256")
    if report.get("human_review_required") is not True or not isinstance(video_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", video_hash):
        return False
    if video_path is not None:
        if not video_path.is_file():
            return False
        digest = hashlib.sha256()
        with video_path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != video_hash:
            return False
    return True


def require_environment() -> None:
    missing = [name for name in ("ffmpeg", "ffprobe") if shutil.which(name) is None]
    if missing:
        raise SystemExit("Missing system tools: " + ", ".join(missing) + ". Install FFmpeg first.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Render and quality-check one Wealth Factory Short locally.")
    parser.add_argument("--input", required=True, type=Path, help="JSON file with title, hook, script, cta and optional style.")
    parser.add_argument("--skip-preflight", action="store_true", help="Skip preflight only when the caller has already run it in this same job.")
    parser.add_argument("--skip-tests", action="store_true", help="Skip unit tests only when the exact commit has already passed CI.")
    args = parser.parse_args()

    require_environment()
    if args.skip_preflight:
        print("0/3 — Preflight already completed by the calling workflow; not repeating it.", flush=True)
    else:
        print("0/3 — Checking complete local prerequisites…", flush=True)
        phase_started = time.perf_counter()
        subprocess.run([sys.executable, "scripts/preflight.py", "--root", str(ROOT)], cwd=ROOT, check=True)
        print(f"TIMING preflight_seconds={time.perf_counter() - phase_started:.2f}", flush=True)
    try:
        payload = json.loads(args.input.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SystemExit("Cannot read input JSON: " + str(exc))
    if not isinstance(payload, dict):
        raise SystemExit("Input JSON must be an object.")
    for key in ("title", "hook", "script", "cta"):
        if not isinstance(payload.get(key), str) or not payload[key].strip():
            raise SystemExit("Input field '" + key + "' must be a non-empty string.")
    title = payload["title"].strip()
    hook = payload["hook"].strip()
    script = payload["script"].strip()
    cta = payload["cta"].strip()
    style = payload.get("style", "explainer-2d")
    if not isinstance(style, str):
        raise SystemExit("Input field 'style' must be a string.")
    style = style.strip()
    if style != "explainer-2d":
        raise SystemExit("Wealth Factory production is locked to the canonical explainer-2d visual identity.")
    character_assignments = payload.get("character_assignments", [])
    dialogue_segments = payload.get("dialogue_segments", [])
    multivoice_test_only = payload.get("multivoice_test_only") is True
    allowed_character_ids = {"naya", "max", "monsieur_frais", "elias"}
    allowed_speakers = allowed_character_ids | {"student_hustler"}
    if dialogue_segments:
        if not isinstance(dialogue_segments, list):
            raise SystemExit("dialogue_segments must be a JSON array.")
        for index, segment in enumerate(dialogue_segments, start=1):
            if not isinstance(segment, dict) or segment.get("character_id") not in allowed_speakers or not isinstance(segment.get("text"), str) or not segment["text"].strip():
                raise SystemExit(f"Invalid explicit speaker/text mapping in dialogue segment {index}.")
            if segment["character_id"] != "student_hustler" and not multivoice_test_only:
                raise SystemExit("Secondary voices are test-only until the full voice/face audit passes.")
    if not isinstance(character_assignments, list):
        raise SystemExit("character_assignments must be a JSON array with one optional character_id per scene.")
    for index, character_id in enumerate(character_assignments, start=1):
        if character_id is not None and (not isinstance(character_id, str) or character_id not in allowed_character_ids):
            raise SystemExit(f"Invalid visual cameo at assignment {index}: {character_id!r}. Student Hustler is the fixed host.")
    word_count = len(re.findall(r"\b[\w'-]+\b", " ".join((hook, script, cta))))
    if word_count < 30:
        raise SystemExit(f"Script too short: {word_count} words; at least 30 required.")

    slug = slugify(title)
    work = ROOT / "work" / slug
    if (work / "clipo-video.mp4").exists():
        raise SystemExit(
            f"Output already exists for '{slug}'. Move or archive the previous work folder before rendering again; "
            "the runner will not overwrite a previously rendered video."
        )
    work.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update({
        "VIDEO_TITLE": title,
        "VIDEO_HOOK": hook,
        "VIDEO_SCRIPT": script,
        "VIDEO_CTA": cta,
        "VIDEO_STYLE": style,
        "VIDEO_CHARACTER_ASSIGNMENTS": json.dumps(character_assignments, ensure_ascii=False),
        "VIDEO_DIALOGUE_SEGMENTS": json.dumps(dialogue_segments, ensure_ascii=False) if dialogue_segments else "",
        "WEALTH_FACTORY_MULTIVOICE_TEST_ONLY": "1" if multivoice_test_only else "0",
        "CLIPO_OUTPUT_DIR": str(work),
        "CLIPO_QA_VIDEO": str(work / "clipo-video.mp4"),
        "CLIPO_QA_SRT": str(work / "subtitles.srt"),
        "CLIPO_QA_META": str(work / "metadata.json"),
        "CLIPO_QA_REPORT": str(work / "verification-report.json"),
        "CLIPO_QA_PROFILE": str(ROOT / "quality" / "wealth-factory-reference.json"),
    })

    if args.skip_tests:
        print("1/3 — Unit tests already passed for this commit in CI; not repeating them in the render job.", flush=True)
    else:
        print("1/3 — Running renderer tests…", flush=True)
        phase_started = time.perf_counter()
        subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"],
                       cwd=ROOT, check=True)
        print(f"TIMING unit_tests_seconds={time.perf_counter() - phase_started:.2f}", flush=True)
    print("2/3 — Rendering locally…", flush=True)
    render_started = time.perf_counter()
    subprocess.run([sys.executable, "render.py"], cwd=ROOT, env=env, check=True)
    print(f"TIMING render_total_seconds={time.perf_counter() - render_started:.2f}", flush=True)
    print("3/3 — Running mandatory Wealth Factory QA…", flush=True)
    qa_started = time.perf_counter()
    qa = subprocess.run([sys.executable, "scripts/verify_video.py"], cwd=ROOT, env=env, check=False)
    print(f"TIMING qa_seconds={time.perf_counter() - qa_started:.2f}", flush=True)
    report_path = work / "verification-report.json"
    if not report_path.is_file():
        raise SystemExit("QA report missing. Output is NOT approved.")
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SystemExit("QA report is invalid. Output is NOT approved: " + str(exc))
    if not qa_is_approved(report, qa.returncode, work / "clipo-video.mp4"):
        status = report.get("status", "invalid") if isinstance(report, dict) else "invalid"
        score = report.get("score", "n/a") if isinstance(report, dict) else "n/a"
        raise SystemExit(f"QA BLOCKED: {status} — {score}/100. Nothing was approved.")
    print("TECHNICAL QA: PASS. HUMAN REVIEW: REQUIRED. No release package created.")
    print(f"Watch the complete MP4 and inspect the contact sheet in: {work}")
    print("After reviewing, run scripts/approve_release.py with the matching work folder.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"Production failed (exit {exc.returncode}). No release package approved.")
