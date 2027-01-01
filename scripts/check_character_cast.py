#!/usr/bin/env python3
"""Enforce immutable Wealth Factory character-to-face and character-to-voice routing."""
from __future__ import annotations
import argparse, json
from pathlib import Path

def load_cast(path: Path) -> dict:
    data=json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or data.get("project") != "Wealth Factory":
        raise ValueError("Invalid Wealth Factory cast manifest")
    chars=data.get("characters",{})
    required={"student_hustler","naya","max","monsieur_frais","elias"}
    if set(chars) != required:
        raise ValueError(f"Cast must contain exactly {sorted(required)}")
    student=chars["student_hustler"]
    if student.get("production_enabled") is not True:
        raise ValueError("Student Hustler must remain production-enabled")
    if student["visual_identity"].get("face_lock") != "immutable_approved_original":
        raise ValueError("Student Hustler face identity lock was changed")
    if student["voice_identity"].get("voice_name") != "Benjamin" or student["voice_identity"].get("voice_source") != "approved_wealth_factory_309_reference":
        raise ValueError("Student Hustler voice must remain the approved Benjamin reference")
    if student["voice_identity"].get("voice_id") is not None:
        raise ValueError("Do not replace Benjamin with a provider-side voice ID")
    expected={
      "naya":"2mKBTbY0l488i1XZBHuM",
      "max":"IcwCKufwWtWEBFbnNWbF",
      "monsieur_frais":"33ritDQDbehrbmfcJgxF",
      "elias":"MLSP9AmMu35LPluu0Mpu"
    }
    for key,voice_id in expected.items():
        entry=chars[key]
        if entry.get("production_enabled") is not False:
            raise ValueError(f"{key} must remain test-only")
        if entry["voice_identity"].get("voice_id") != voice_id:
            raise ValueError(f"Voice identity mismatch for {key}")
        if entry["visual_identity"].get("asset_status") != "awaiting_original_user_reference":
            raise ValueError(f"Unverified visual identity for {key}")
        if entry["visual_identity"].get("head_asset") is not None:
            raise ValueError(f"Unapproved head asset assigned to {key}")
    renderer=data.get("current_renderer",{})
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
    resolved=[]
    for index,segment in enumerate(segments):
        character_id=segment.get("character_id")
        if not isinstance(character_id,str) or not character_id:
            raise ValueError(f"Dialogue segment {index} has no explicit character_id")
        character=resolve_character(data,character_id)
        if not isinstance(segment.get("text"),str) or not segment["text"].strip():
            raise ValueError(f"Dialogue segment {index} has no text")
        if not character.get("production_enabled") and not allow_test:
            raise ValueError(f"{character_id} is test-only and cannot enter production dialogue")
        voice=character["voice_identity"]
        visual=character["visual_identity"]
        if character_id=="student_hustler":
            if voice["voice_name"]!="Benjamin" or visual["face_lock"]!="immutable_approved_original":
                raise ValueError("Student Hustler voice/face invariant failed")
        else:
            if not voice.get("voice_id") or visual.get("asset_status")!="approved":
                raise ValueError(f"{character_id} requires its own approved visual and voice assets")
        resolved.append({"character_id":character_id,"voice_provider":voice["provider"],"voice_id":voice.get("voice_id"),"visual_identity":visual})
    return resolved

def main() -> int:
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument("--manifest-only",action="store_true")
    args=parser.parse_args()
    data=load_cast(args.root/"config/character-cast.json")
    print("CAST REGISTRY: PASS (5 characters; unique voice bindings)")
    print("STUDENT HUSTLER: PASS (original HD face + Benjamin production voice locked)")
    print("SECONDARY CHARACTERS: PASS (four dedicated voice IDs reserved; production disabled pending original face assets)")
    print("CURRENT RENDERER: PASS (single uninterrupted Benjamin narration unchanged)")
    print("MULTI-SPEAKER PRODUCTION: BLOCKED until speaker-aware renderer, original visual assets and end-to-end tests pass")
    return 0

if __name__=="__main__":
    try: raise SystemExit(main())
    except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as exc:
        raise SystemExit(f"CAST ROUTING QA BLOCKED: {exc}")
