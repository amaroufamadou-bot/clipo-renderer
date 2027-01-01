#!/usr/bin/env python3
"""Validate bundled Wealth Factory secondary character visual references."""
from __future__ import annotations
import argparse, json
from pathlib import Path
from PIL import Image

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
    if refs.get("status") != "reference_assets_bundled_pending_sprite_rig_and_multivoice_validation":
        raise ValueError("Visual assets must remain explicitly pending sprite and multivoice validation")
    source = refs.get("reference_source", {})
    if source.get("magnific_creation") != "bxa9lz35Y2":
        raise ValueError("The user's original cast sheet must remain the master reference")
    palette = source.get("palette", {})
    if palette.get("deep_navy") != "#06142F" or palette.get("orange") != "#FF9700":
        raise ValueError("Wealth Factory palette anchors changed")
    student = refs.get("student_hustler", {})
    if student.get("unchanged") is not True or student.get("voice") != "Benjamin" or student.get("lock") != "immutable_approved_original":
        raise ValueError("Student Hustler identity and Benjamin voice must remain immutable")
    root = root.resolve()
    # Validate the complete voice routing table before touching any image files.
    # This ensures a cross-character voice collision is reported as the root cause.
    for key, (_sheet_id, _expression_id, voice_id) in EXPECTED.items():
        voice = refs["characters"][key]["voice"]
        cast_voice = cast["characters"][key]["voice_identity"]
        if voice.get("voice_id") != voice_id or cast_voice.get("voice_id") != voice_id:
            raise ValueError(f"Voice-to-character binding mismatch for {key}")
    for key, (sheet_id, expression_id, voice_id) in EXPECTED.items():
        visual = refs["characters"][key]["visual"]
        voice = refs["characters"][key]["voice"]
        cast_entry = cast["characters"][key]
        if visual.get("character_sheet") != sheet_id or visual.get("expression_sheet") != expression_id:
            raise ValueError(f"Reference ID mismatch for {key}")
        paths = visual.get("asset_paths", {})
        folder = {"naya": "naya", "max": "max", "monsieur_frais": "monsieur-frais", "elias": "elias"}[key]
        expected_paths = (f"assets/characters/{folder}/reference-sheet.jpg", f"assets/characters/{folder}/expressions.jpg", f"assets/characters/{folder}/portrait.jpg")
        if (paths.get("character_sheet"), paths.get("expression_sheet"), paths.get("portrait")) != expected_paths:
            raise ValueError(f"Local asset mapping mismatch for {key}")
        if voice.get("voice_id") != voice_id or cast_entry["voice_identity"].get("voice_id") != voice_id:
            raise ValueError(f"Voice-to-character binding mismatch for {key}")
        for relative in expected_paths:
            path = (root / relative).resolve()
            try:
                path.relative_to(root)
            except ValueError as exc:
                raise ValueError(f"Asset path escapes repository root: {relative}") from exc
            if not path.is_file() or path.stat().st_size < 10_000:
                raise ValueError(f"Bundled image missing or too small: {relative}")
            with Image.open(path) as image:
                image.verify()
            with Image.open(path) as image:
                if image.format != "JPEG" or image.width < 512 or image.height < 512:
                    raise ValueError(f"Image is not a valid high-resolution JPEG: {relative} ({image.format} {image.size})")
        if visual.get("approval_required") is not False or visual.get("production_ready") is not False:
            raise ValueError(f"{key} must be marked integrated as a reference but not production-ready")
        if cast_entry.get("production_enabled") is not False:
            raise ValueError(f"{key} must remain disabled pending sprite and voice integration")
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
    print("VISUAL REFERENCES: PASS (12 local JPEG files decode and meet minimum dimensions)")
    print("VOICE BINDINGS: PASS (4 dedicated unique voice IDs match their character IDs)")
    print("STUDENT HUSTLER: PASS (original face and Benjamin voice unchanged)")
    print("VISUAL CAMEOS: READY (dedicated portrait assets are bundled; explicit scene assignments required)")
    print("PRODUCTION VOICES: BLOCKED (multivoice renderer and end-to-end voice routing are not yet validated)")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise SystemExit(f"CHARACTER VISUAL REFERENCE QA BLOCKED: {exc}")
