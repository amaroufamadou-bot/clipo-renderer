#!/usr/bin/env python3
"""Enforce immutable Wealth Factory character-to-face and character-to-voice routing."""
from __future__ import annotations
import argparse, json
from pathlib import Path

EXPECTED = {
    "naya": ("2mKBTbY0l488i1XZBHuM", "assets/characters/naya/reference-sheet.jpg", "assets/characters/naya/expressions.jpg", "assets/characters/naya/portrait.jpg"),
    "max": ("IcwCKufwWtWEBFbnNWbF", "assets/characters/max/reference-sheet.jpg", "assets/characters/max/expressions.jpg", "assets/characters/max/portrait.jpg"),
    "monsieur_frais": ("33ritDQDbehrbmfcJgxF", "assets/characters/monsieur-frais/reference-sheet.jpg", "assets/characters/monsieur-frais/expressions.jpg", "assets/characters/monsieur-frais/portrait.jpg"),
    "elias": ("MLSP9AmMu35LPluu0Mpu", "assets/characters/elias/reference-sheet.jpg", "assets/characters/elias/expressions.jpg", "assets/characters/elias/portrait.jpg"),
}

def load_cast(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or data.get("project") != "Wealth Factory":
        raise ValueError("Invalid Wealth Factory cast manifest")
    chars = data.get("characters", {})
    required = {"student_hustler", *EXPECTED}
    if set(chars) != required:
        raise ValueError(f"Cast must contain exactly {sorted(required)}")
    student = chars["student_hustler"]
    if student.get("production_enabled") is not True:
        raise ValueError("Student Hustler must remain production-enabled")
    if student["visual_identity"].get("face_lock") != "immutable_approved_original":
        raise ValueError("Student Hustler face identity lock was changed")
    if student["voice_identity"].get("voice_name") != "Benjamin" or student["voice_identity"].get("voice_source") != "approved_wealth_factory_309_reference":
        raise ValueError("Student Hustler voice must remain the approved Benjamin reference")
    if student["voice_identity"].get("voice_id") is not None:
        raise ValueError("Do not replace Benjamin with a provider-side voice ID")
    root = path.resolve().parents[1]
    seen = set()
    for key, (voice_id, sheet, expressions, portrait) in EXPECTED.items():
        entry = chars[key]
        visual = entry["visual_identity"]
        voice = entry["voice_identity"]
        if entry.get("production_enabled") is not False:
            raise ValueError(f"{key} must remain disabled until the speaker-aware renderer passes")
        if voice.get("voice_id") != voice_id or voice_id in seen:
            raise ValueError(f"Voice identity mismatch or duplicate voice ID for {key}")
        seen.add(voice_id)
        if visual.get("asset_status") != "reference_assets_bundled_pending_sprite_rig":
            raise ValueError(f"{key} visual status must remain explicit until sprite rigging")
        if visual.get("reference_sheet") != sheet or visual.get("expression_sheet") != expressions or visual.get("portrait_asset") != portrait:
            raise ValueError(f"Visual file mapping mismatch for {key}")
        for relative in (sheet, expressions, portrait):
            candidate = (root / relative).resolve()
            try:
                candidate.relative_to(root)
            except ValueError as exc:
                raise ValueError(f"Character asset escapes repository root: {relative}") from exc
            if not candidate.is_file() or candidate.stat().st_size < 10_000:
                raise ValueError(f"Bundled character reference missing or too small: {relative}")
        if visual.get("head_asset") is not None or visual.get("expression_assets") != []:
            raise ValueError(f"{key} must not claim cutout sprites/rigged expression assets before they exist")
    renderer = data.get("current_renderer", {})
    if renderer.get("narration") != "one uninterrupted Benjamin VoxCPM2 master take":
        raise ValueError("Current production narration path must remain unchanged")
    if renderer.get("speaker_level_voice_switching") is not False:
        raise ValueError("Multivoice routing cannot be enabled before full renderer validation")
    return data

def resolve_character(data: dict, character_id: str) -> dict:
    try:
        return data["characters"][character_id]
    except KeyError as exc:
        raise ValueError(f"Unknown character_id: {character_id}") from exc

def validate_dialogue(data: dict, segments: list[dict], allow_test: bool=False) -> list[dict]:
    resolved = []
    for index, segment in enumerate(segments):
        character_id = segment.get("character_id")
        if not isinstance(character_id, str) or not character_id:
            raise ValueError(f"Dialogue segment {index} has no explicit character_id")
        character = resolve_character(data, character_id)
        if not isinstance(segment.get("text"), str) or not segment["text"].strip():
            raise ValueError(f"Dialogue segment {index} has no text")
        if not character.get("production_enabled") and not allow_test:
            raise ValueError(f"{character_id} is disabled and cannot enter production dialogue")
        voice = character["voice_identity"]
        visual = character["visual_identity"]
        if character_id == "student_hustler":
            if voice["voice_name"] != "Benjamin" or visual["face_lock"] != "immutable_approved_original":
                raise ValueError("Student Hustler voice/face invariant failed")
        else:
            if not voice.get("voice_id"):
                raise ValueError(f"{character_id} has no dedicated voice route")
            if allow_test:
                if not visual.get("portrait_asset") or visual.get("asset_status") != "reference_assets_bundled_pending_sprite_rig":
                    raise ValueError(f"{character_id} requires its own bundled portrait for test-only dialogue")
            elif not character.get("production_enabled") or visual.get("asset_status") != "approved":
                raise ValueError(f"{character_id} requires an approved production sprite and voice route")
        resolved.append({"character_id": character_id, "voice_provider": voice["provider"],
                         "voice_id": voice.get("voice_id"), "visual_identity": visual})
    return resolved

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--manifest-only", action="store_true")
    args = parser.parse_args()
    data = load_cast(args.root / "config/character-cast.json")
    print("CAST REGISTRY: PASS (5 explicit character identities)")
    print("STUDENT HUSTLER: PASS (original HD face + Benjamin production voice locked)")
    print("SECONDARY REFERENCES: PASS (4 local reference sheets + 4 expression sheets + 4 portrait assets; unique voice IDs)")
    print("SECONDARY PRODUCTION: BLOCKED (reference sheets are not cutout sprites; multivoice renderer not validated)")
    print("CURRENT RENDERER: PASS (single uninterrupted Benjamin narration unchanged)")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise SystemExit(f"CAST ROUTING QA BLOCKED: {exc}")
