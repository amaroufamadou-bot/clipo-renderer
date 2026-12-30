#!/usr/bin/env python3
"""Create a source-grounded Wealth Factory editorial brief from a JSON research spec."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from wealth_factory.editorial import validate_brief
from wealth_factory.editorial_quality import validate_editorial_quality
from wealth_factory.script_drafter import build_source_grounded_draft


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="JSON with title, audience, angle, sources, claims and CTA")
    parser.add_argument("--output", type=Path, required=True, help="Destination JSON brief")
    args = parser.parse_args()
    try:
        spec_path = args.input.resolve()
        if not spec_path.is_file():
            raise ValueError("Input JSON file does not exist.")
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        if not isinstance(spec, dict):
            raise ValueError("Input must be a JSON object.")
        brief = build_source_grounded_draft(
            title=spec.get("title"),
            pillar=spec.get("pillar", "general"),
            audience=spec.get("audience"),
            angle=spec.get("angle"),
            sources=spec.get("sources"),
            claims=spec.get("claims"),
            cta=spec.get("cta"),
            episode_id=spec.get("episode_id"),
            format=spec.get("format", "EXPLAINER"),\n            domain=spec.get("domain", "finance"),
        )
        errors, warnings = validate_brief(brief)
        errors.extend(validate_editorial_quality(brief))
        if errors:
            raise ValueError("Draft needs editorial completion before it can enter the pipeline:\n- " + "\n- ".join(errors))
        destination = args.output.resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(brief, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"DRAFT CREATED: {destination}")
        print(f"Hook alternatives: {len(brief['hook_options'])}")
        print(f"Source-linked narration beats: {len(brief['beats'])}")
        print("Fact-check status: PENDING — human verification required.")
        for warning in warnings:
            print(f"WARNING: {warning}")
        return 0
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        print(f"DRAFT BLOCKED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
