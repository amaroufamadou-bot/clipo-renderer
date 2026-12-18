#!/usr/bin/env python3
"""Run the Wealth Factory renderer and QA locally, without GitHub Actions or paid APIs."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "models" / "en_US-lessac-medium.onnx"
MODEL_CONFIG = ROOT / "models" / "en_US-lessac-medium.onnx.json"


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug[:48] or "wealth-factory-video"


def qa_is_approved(report: dict, exit_code: int) -> bool:
    """Only a successful verifier process with an explicit PASS may proceed."""
    return exit_code == 0 and report.get("status") == "PASS"


def require_environment() -> None:
    missing = [name for name in ("ffmpeg", "ffprobe") if shutil.which(name) is None]
    if missing:
        raise SystemExit("Missing system tools: " + ", ".join(missing) + ". Install FFmpeg first.")
    if not MODEL.is_file() or not MODEL_CONFIG.is_file():
        raise SystemExit(
            "Piper voice model is missing. Follow docs/SELF_HOSTED.md to install "
            "en_US-lessac-medium.onnx and its .json config."
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Render and quality-check one Wealth Factory Short locally.")
    parser.add_argument("--input", required=True, type=Path, help="JSON file with title, hook, script, cta and optional style.")
    parser.add_argument("--approve-human-review", action="store_true",
                        help="After QA PASS, copy the result into releases/. Only use after watching the full video.")
    args = parser.parse_args()

    require_environment()
    payload = json.loads(args.input.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise SystemExit("Input JSON must be an object.")
    title = str(payload.get("title", "")).strip()
    hook = str(payload.get("hook", "")).strip()
    script = str(payload.get("script", "")).strip()
    cta = str(payload.get("cta", "")).strip()
    style = str(payload.get("style", "explainer-2d")).strip()
    if not all((title, hook, script, cta)):
        raise SystemExit("Required fields: title, hook, script and cta.")
    if style not in ("explainer-2d", "navy-gold", "editorial", "terminal"):
        raise SystemExit("Unsupported style.")
    word_count = len(re.findall(r"\b[\w'-]+\b", " ".join((hook, script, cta))))
    if word_count < 30:
        raise SystemExit(f"Script too short: {word_count} words; at least 30 required.")

    slug = slugify(title)
    work = ROOT / "work" / slug
    work.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update({
        "VIDEO_TITLE": title,
        "VIDEO_HOOK": hook,
        "VIDEO_SCRIPT": script,
        "VIDEO_CTA": cta,
        "VIDEO_STYLE": style,
        "CLIPO_OUTPUT_DIR": str(work),
        "CLIPO_QA_VIDEO": str(work / "clipo-video.mp4"),
        "CLIPO_QA_SRT": str(work / "subtitles.srt"),
        "CLIPO_QA_META": str(work / "metadata.json"),
        "CLIPO_QA_REPORT": str(work / "verification-report.json"),
        "CLIPO_QA_PROFILE": str(ROOT / "quality" / "wealth-factory-reference.json"),
    })

    print("1/3 — Running renderer tests…", flush=True)
    subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"],
                   cwd=ROOT, check=True)
    print("2/3 — Rendering locally…", flush=True)
    subprocess.run([sys.executable, "render.py"], cwd=ROOT, env=env, check=True)
    print("3/3 — Running mandatory Wealth Factory QA…", flush=True)
    qa = subprocess.run([sys.executable, "scripts/verify_video.py"], cwd=ROOT, env=env, check=False)
    report_path = work / "verification-report.json"
    if not report_path.is_file():
        raise SystemExit("QA report missing. Output is NOT approved.")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if not qa_is_approved(report, qa.returncode):
        raise SystemExit(f"QA BLOCKED: {report.get('status')} — {report.get('score')}/100. Nothing was approved.")
    if report.get("human_review_required", True) and not args.approve_human_review:
        print("TECHNICAL QA: PASS. HUMAN REVIEW: REQUIRED. Not copied to releases/.")
        print(f"Inspect the complete MP4 and contact sheet in: {work}")
        return 0

    release = ROOT / "releases" / slug
    release.mkdir(parents=True, exist_ok=True)
    for name in ("clipo-video.mp4", "subtitles.srt", "metadata.json",
                 "verification-report.json", "verification-contact-sheet.jpg", "credits.txt"):
        source = work / name
        if source.is_file():
            shutil.copy2(source, release / name)
    approval = {
        "technical_qa": report.get("status"),
        "score": report.get("score"),
        "human_review": "approved by operator via --approve-human-review",
        "publication": "NOT PUBLISHED — upload must be a separate explicit action",
    }
    (release / "approval.json").write_text(json.dumps(approval, indent=2), encoding="utf-8")
    print(f"RELEASE PACKAGE READY (not published): {release}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"Production failed (exit {exc.returncode}). No release package approved.")
