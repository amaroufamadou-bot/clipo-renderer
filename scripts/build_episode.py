#!/usr/bin/env python3
"""Validate a sourced episode brief and compile local renderer inputs."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from wealth_factory.editorial import compile_episode, validate_brief


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a sourced Wealth Factory episode package.")
    parser.add_argument("--brief", type=Path, required=True, help="Structured editorial brief JSON.")
    parser.add_argument("--output", type=Path, default=ROOT / "work", help="Local output directory.")
    args = parser.parse_args()
    try:
        brief = json.loads(args.brief.read_text(encoding="utf-8"))
        errors, warnings = validate_brief(brief)
        if errors:
            print("BRIEF BLOCKED")
            for error in errors:
                print(f"- {error}")
            return 2
        path, warnings = compile_episode(brief, args.output)
        print(f"EPISODE PACKAGE CREATED: {path}")
        for warning in warnings:
            print(f"WARNING: {warning}")
        print("This is a draft package, not an approved or published video.")
        print("Next: human fact-check, local render, automated QA, full human video review.")
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
