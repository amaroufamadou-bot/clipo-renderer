#!/usr/bin/env python3
"""Validate saved Wealth Factory secondary character visual references."""
from __future__ import annotations
import argparse, json
from pathlib import Path

EXPECTED = {
    "naya": ("Dozqm6Npcl", "YMifXbaWeC", "2mKBTbY0l488i1XZBHuM"),
    "max": ("Dozqmi6pcl", "fHBUk6jCDY", "IcwCKufwWtWEBFbnNWbF"),
    "monsieur_frais": ("UP1W6q0wny", "5jfNSYMKxe", "33ritDQDbehrbmfcJgxF"),
    "elias": ("huelqVYvqL", "fHBUkM6CDY", "MLSP9AmMu35LPluu0Mpu"),
}

def validate(root: Path) -> dict:
    refs = json.loads((root / "config/character-visual-references.json").read_text(encoding="utf-8"))
    cast = json.loads((root / "config/character-cast.json").read_text(encoding="utf-8"))
    if refs.get("schema_version") != 1 or refs.get("project") != "Wealth Factory":
        raise ValueError("Invalid visual reference registry")
    if refs.get("status") != "reference_assets_generated_pending_user_visual_approval":
        raise ValueError("Secondary visual assets must remain pending user approval")
    source = refs.get("reference_source", {})
    if source.get("magnific_creation") != "bxa9lz35Y2":
        raise ValueError("The user's original cast sheet must remain the master reference")
    palette = source.get("palette", {})
    if palette.get("deep_navy") != "#06142F" or palette.get("orange") != "#FF9700":
        raise ValueError("Wealth Factory palette anchors changed")
    if refs.get("student_hustler", {}).get("unchanged") is not True:
        raise ValueError("Student Hustler must remain unchanged")
    if refs["student_hustler"].get("voice") != "Benjamin":
        raise ValueError("Student Hustler must retain Benjamin")
    if refs["student_hustler"].get("lock") != "immutable_approved_original":
        raise ValueError("Student Hustler identity lock changed")
    for key, (sheet, expressions, voice_id) in EXPECTED.items():
        visual = refs.get("characters", {}).get(key, {}).get("visual", {})
        voice = refs["characters"][key].get("voice", {})
        cast_entry = cast["characters"][key]
        if visual.get("character_sheet") != sheet or visual.get("expression_sheet") != expressions:
            raise ValueError(f"Visual reference mismatch for {key}")
        for field in ("character_sheet_url", "expression_sheet_url"):
            url = visual.get(field, "")
            if not url.startswith("https://www.magnific.com/app/creation/"):
                raise ValueError(f"Missing saved Magnific reference URL for {key}: {field}")
        if voice.get("voice_id") != voice_id or cast_entry["voice_identity"].get("voice_id") != voice_id:
            raise ValueError(f"Voice-to-character binding mismatch for {key}")
        if visual.get("approval_required") is not True or cast_entry.get("production_enabled") is not False:
            raise ValueError(f"{key} must remain disabled pending visual approval")
    if refs.get("production_policy", {}).get("secondary_characters_enabled") is not False:
        raise ValueError("Secondary characters cannot be enabled before end-to-end validation")
    if refs.get("production_policy", {}).get("renderer_mode") != "single_voice_benjamin":
        raise ValueError("Current production renderer must remain unchanged")
    return refs

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    validate(args.root)
    print("VISUAL REFERENCES: PASS (four saved character sheets + four expression sheets)")
    print("VOICE BINDINGS: PASS (each secondary character retains its reserved unique voice)")
    print("STUDENT HUSTLER: PASS (original face and Benjamin voice unchanged)")
    print("PRODUCTION GATE: PASS (secondary cast remains disabled pending approval)")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise SystemExit(f"CHARACTER VISUAL REFERENCE QA BLOCKED: {exc}")
