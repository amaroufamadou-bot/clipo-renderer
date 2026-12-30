#!/usr/bin/env python3
"""Fail-closed preparation of a render package from one reviewed editorial brief."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.monetization_preflight import validate_release_policy
from wealth_factory.editorial import validate_brief, compile_episode
from wealth_factory.originality import check_episode_originality
from wealth_factory.editorial_quality import validate_editorial_quality, write_editorial_plan


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--brief", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "work" / "approved")
    parser.add_argument("--internal-test", action="store_true",
                        help="Allow an unpublished test render while keeping human fact-check and rights reviews pending.")
    parser.add_argument("--video-number", type=int)
    parser.add_argument("--creative-mode", choices=("STANDARD", "EXPERIMENTAL"))
    args = parser.parse_args()
    if (args.video_number is None) != (args.creative_mode is None):
        parser.error("--video-number and --creative-mode must be supplied together")
    try:
        brief_path = args.brief.resolve()
        if ROOT not in brief_path.parents or not brief_path.is_file():
            raise ValueError("Brief must be an existing JSON file inside the repository.")
        brief = json.loads(brief_path.read_text(encoding="utf-8"))
        if not isinstance(brief, dict):
            raise ValueError("Brief must be a JSON object.")
        if args.video_number is not None:
            brief["video_number"] = args.video_number
            brief["creative_mode"] = args.creative_mode
        policy_errors = [] if args.internal_test else validate_release_policy(brief)
        structural_errors, warnings = validate_brief(brief)
        originality_errors = check_episode_originality(brief, ROOT / "episodes")
        editorial_errors = validate_editorial_quality(brief)
        errors = policy_errors + structural_errors + originality_errors + editorial_errors
        if errors:
            print("APPROVED EPISODE PREPARATION BLOCKED")
            for error in errors:
                print(f"- {error}")
            return 2
        output_root = args.output.resolve()
        if ROOT not in output_root.parents and output_root != ROOT:
            raise ValueError("Output directory must remain inside the repository workspace.")
        destination, compile_warnings = compile_episode(brief, output_root)
        (destination / "source-brief.json").write_text(json.dumps(brief, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
        render_input = destination / "render-input.json"
        if not render_input.is_file():
            raise ValueError("Renderer input was not generated.")
        write_editorial_plan(brief, destination)
        stage = "INTERNAL TEST — NOT APPROVED FOR RELEASE" if args.internal_test else "REVIEW CANDIDATE — HUMAN RELEASE APPROVAL REQUIRED"
        print(f"{stage}: {brief['episode_id']}")
        print(f"EDITORIAL PLAN: {(destination / 'editorial-plan.md').relative_to(ROOT)}")
        print(f"RENDER INPUT: {render_input.relative_to(ROOT)}")
        if args.internal_test:
            print("Human fact-check, originality confirmation and asset-rights review remain pending.")
        print("No upload or public release is authorized.")
        for warning in warnings + compile_warnings:
            print(f"WARNING: {warning}")
        return 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"PREPARATION BLOCKED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
