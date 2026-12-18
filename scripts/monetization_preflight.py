#!/usr/bin/env python3
"""Fail-closed editorial, factuality and commercial-rights gate for Wealth Factory."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path
from typing import Any


def _aware_timestamp(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.tzinfo is not None and parsed.utcoffset() is not None
    except (TypeError, ValueError, OverflowError):
        return False


def validate_release_policy(brief: Any) -> list[str]:
    """Return blockers. This validates declarations, not the truth of declarations."""
    errors: list[str] = []
    if not isinstance(brief, dict):
        return ["Brief must be a JSON object."]

    fact = brief.get("fact_check")
    if not isinstance(fact, dict) or fact.get("status") != "completed":
        errors.append("Human fact-check must be completed before rendering.")
    else:
        if not isinstance(fact.get("reviewer"), str) or not fact["reviewer"].strip():
            errors.append("Fact-check must identify its human reviewer.")
        if not _aware_timestamp(fact.get("reviewed_at")):
            errors.append("Fact-check requires a timezone-aware ISO-8601 reviewed_at timestamp.")
        if fact.get("claims_verified") is not True:
            errors.append("Fact-check must explicitly confirm claims_verified=true.")

    originality = brief.get("originality_review")
    if not isinstance(originality, dict):
        errors.append("A completed originality_review declaration is required.")
    else:
        for field in ("original_angle", "viewer_value", "transformation_notes"):
            value = originality.get(field)
            if not isinstance(value, str) or len(value.strip()) < 60:
                errors.append(f"Originality review requires '{field}' with at least 60 characters.")
        if originality.get("checked_against_published_videos") is not True:
            errors.append("Originality review must confirm comparison with previously published videos.")
        if not isinstance(originality.get("reviewer"), str) or not originality["reviewer"].strip():
            errors.append("Originality review must identify its reviewer.")
        if not _aware_timestamp(originality.get("reviewed_at")):
            errors.append("Originality review requires a timezone-aware ISO-8601 timestamp.")

    rights = brief.get("asset_rights")
    if not isinstance(rights, list) or not rights:
        errors.append("asset_rights must document every visual, audio and music asset; an empty list is not accepted.")
    else:
        seen: set[str] = set()
        for index, asset in enumerate(rights, 1):
            if not isinstance(asset, dict):
                errors.append(f"Asset rights record #{index} must be an object.")
                continue
            asset_id = asset.get("asset_id")
            if not isinstance(asset_id, str) or not asset_id.strip():
                errors.append(f"Asset rights record #{index} needs a non-empty asset_id.")
            elif asset_id in seen:
                errors.append(f"Duplicate asset rights record: {asset_id}.")
            else:
                seen.add(asset_id)
            for field in ("origin", "license", "evidence"):
                if not isinstance(asset.get(field), str) or not asset[field].strip():
                    errors.append(f"Asset {asset_id or index}: '{field}' must be documented.")
            if asset.get("commercial_use_allowed") is not True:
                errors.append(f"Asset {asset_id or index}: commercial_use_allowed must be explicitly true.")
            evidence = asset.get("evidence", "")
            if isinstance(evidence, str) and re.search(r"(?i)\b(unknown|unverified|not sure|tbd)\b", evidence):
                errors.append(f"Asset {asset_id or index}: evidence is uncertain.")

    rights_review = brief.get("rights_review")
    if not isinstance(rights_review, dict) or rights_review.get("status") != "completed":
        errors.append("A completed human rights_review is required.")
    else:
        if not isinstance(rights_review.get("reviewer"), str) or not rights_review["reviewer"].strip():
            errors.append("Rights review must identify its reviewer.")
        if not _aware_timestamp(rights_review.get("reviewed_at")):
            errors.append("Rights review requires a timezone-aware ISO-8601 timestamp.")
        if rights_review.get("all_assets_cleared") is not True:
            errors.append("Rights review must explicitly confirm all_assets_cleared=true.")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Fail-closed monetization and rights preflight.")
    parser.add_argument("--brief", required=True, type=Path)
    args = parser.parse_args()
    try:
        brief = json.loads(args.brief.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"POLICY BLOCKED: cannot read brief: {exc}", file=sys.stderr)
        return 2
    errors = validate_release_policy(brief)
    if errors:
        print("WEALTH FACTORY POLICY GATE: BLOCKED")
        for error in errors:
            print(f"- {error}")
        print("No render or publication is authorized.")
        return 2
    print("WEALTH FACTORY POLICY GATE: DECLARATIONS COMPLETE")
    print("Declarations are not independently verified; full-video review and release approval remain mandatory.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
