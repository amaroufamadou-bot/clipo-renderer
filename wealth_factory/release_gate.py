"""Fail-closed human editorial, rights and 50-point release gate."""
from __future__ import annotations

import datetime as dt
from typing import Any

from scripts.monetization_preflight import validate_release_policy

CRITICAL_CHECKLIST_ITEMS = {17, 18, 29, 41, 42, 46, 47, 48, 49, 50}


def _aware_timestamp(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.tzinfo is not None and parsed.utcoffset() is not None
    except (TypeError, ValueError, OverflowError):
        return False


def validate_complete_release(brief: Any, review: Any, video_sha256: str) -> list[str]:
    """Validate human-entered clearance declarations and checklist against exact MP4."""
    if not isinstance(brief, dict):
        return validate_release_policy(brief)
    if not isinstance(review, dict):
        return validate_release_policy(brief) + ["A structured human release-review record is required."]

    # Keep the source brief immutable in the artifact. The human review carries
    # the completed factuality/originality/rights declarations used for release.
    effective = dict(brief)
    clearance = review.get("clearance")
    if not isinstance(clearance, dict):
        clearance = {}
    for key in ("fact_check", "originality_review", "asset_rights", "rights_review"):
        if key in clearance:
            effective[key] = clearance[key]
    plan = dict(brief.get("editorial_plan", {})) if isinstance(brief.get("editorial_plan"), dict) else {}
    voice = dict(plan.get("voice_and_audio", {})) if isinstance(plan.get("voice_and_audio"), dict) else {}
    if isinstance(clearance.get("voice_and_audio"), dict):
        voice.update(clearance["voice_and_audio"])
    plan["voice_and_audio"] = voice
    effective["editorial_plan"] = plan

    errors = validate_release_policy(effective)
    originality = effective.get("originality_review")
    if not isinstance(originality, dict) or originality.get("status") != "completed":
        errors.append("Originality review status must be completed.")
    rights_review = effective.get("rights_review")
    if not isinstance(rights_review, dict) or rights_review.get("status") != "completed":
        errors.append("Rights review status must be completed.")
    for field in ("continuous_narration_checked", "silence_reviewed", "music_sfx_rights_reviewed"):
        if voice.get(field) is not True:
            errors.append(f"Rendered audio review must explicitly set {field}=true.")

    if not isinstance(video_sha256, str) or len(video_sha256) != 64 or review.get("video_sha256") != video_sha256:
        errors.append("Human release review must identify the exact MP4 SHA-256.")
    if not isinstance(review.get("reviewer"), str) or not review["reviewer"].strip():
        errors.append("Human release review must identify its reviewer.")
    if not _aware_timestamp(review.get("reviewed_at")):
        errors.append("Human release review requires a timezone-aware ISO-8601 reviewed_at timestamp.")

    checklist = review.get("checklist")
    if not isinstance(checklist, list) or len(checklist) != 50:
        errors.append("The release checklist must contain exactly 50 numbered items.")
        return errors
    by_id: dict[int, dict[str, Any]] = {}
    for entry in checklist:
        if not isinstance(entry, dict) or isinstance(entry.get("id"), bool) or not isinstance(entry.get("id"), int):
            errors.append("Every checklist entry must have an integer id from 1 to 50.")
            continue
        item_id = entry["id"]
        if item_id in by_id:
            errors.append(f"Duplicate checklist item: {item_id}.")
            continue
        by_id[item_id] = entry
        status = entry.get("status")
        if not isinstance(status, str) or status not in {"PASS", "FIX", "N/A"}:
            errors.append(f"Checklist item {item_id}: status must be PASS, FIX or N/A.")
        elif status == "FIX":
            errors.append(f"Checklist item {item_id} is marked FIX; release is blocked.")
        elif status == "N/A":
            note = entry.get("note")
            if not isinstance(note, str) or not note.strip():
                errors.append(f"Checklist item {item_id}: N/A requires a written reason.")
            if item_id in CRITICAL_CHECKLIST_ITEMS:
                errors.append(f"Checklist item {item_id} is mandatory and cannot be N/A.")
    missing = sorted(set(range(1, 51)) - set(by_id))
    extra = sorted(set(by_id) - set(range(1, 51)))
    if missing:
        errors.append("Missing checklist items: " + ", ".join(map(str, missing)) + ".")
    if extra:
        errors.append("Invalid checklist item ids: " + ", ".join(map(str, extra)) + ".")
    return errors
