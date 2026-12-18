#!/usr/bin/env python3
"""Validate a sourced episode brief and compile renderer inputs on any runner."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from wealth_factory.cadence import validate_assignment
from wealth_factory.editorial import compile_episode, validate_brief


def validate_production_assignment(brief: dict, video_number: int, creative_mode: str) -> list[str]:
    errors: list[str] = []
    try:
        validate_assignment(video_number, creative_mode)
    except ValueError as exc:
        errors.append(str(exc))
        return errors
    if creative_mode == "EXPERIMENTAL":
        for key in ("experiment_note", "distinctive_value"):
            if not isinstance(brief.get(key), str) or len(brief[key].strip()) < 20:
                errors.append(f"EXPERIMENTAL video requires '{key}' with at least 20 characters.")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a sourced Wealth Factory episode package.")
    parser.add_argument("--brief", type=Path, required=True, help="Structured editorial brief JSON.")
    parser.add_argument("--output", type=Path, default=ROOT / "work", help="Runner workspace output directory.")
    parser.add_argument("--video-number", type=int, help="Published-channel sequence number for this episode.")
    parser.add_argument("--creative-mode", choices=("STANDARD", "EXPERIMENTAL"), help="Mode assigned by the cadence.")
    args = parser.parse_args()
    if (args.video_number is None) != (args.creative_mode is None):
        parser.error("--video-number and --creative-mode must be supplied together.")
    try:
        brief_path = args.brief.resolve()
        brief = json.loads(brief_path.read_text(encoding="utf-8"))
        if not isinstance(brief, dict):
            raise ValueError("Brief must be a JSON object.")
        if args.video_number is not None:
            cadence_errors = validate_production_assignment(brief, args.video_number, args.creative_mode)
            if cadence_errors:
                print("CADENCE BLOCKED")
                for error in cadence_errors:
                    print(f"- {error}")
                return 2
            brief["video_number"] = args.video_number
            brief["creative_mode"] = args.creative_mode
        errors, warnings = validate_brief(brief)
        if errors:
            print("BRIEF BLOCKED")
            for error in errors:
                print(f"- {error}")
            return 2
        path, warnings = compile_episode(brief, args.output)
        print(f"EPISODE PACKAGE CREATED: {path}")
        if args.video_number is not None:
            print(f"CADENCE: video #{args.video_number} — {args.creative_mode}")
        for warning in warnings:
            print(f"WARNING: {warning}")
        print("This is a draft package, not an approved or published video.")
        print("Next: cloud render, mandatory QA, then full human review.")
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
