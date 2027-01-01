#!/usr/bin/env python3
"""Guard Wealth Factory voice separation: Benjamin production, new cast test-only."""
import json
from pathlib import Path

path = Path("config/character-voices.json")
data = json.loads(path.read_text(encoding="utf-8"))
characters = data["characters"]
student = characters["Student Hustler"]
assert student["status"] == "existing_approved", "Student Hustler approved voice status changed"
assert student["voice"] == "Benjamin", "Student Hustler production voice must remain Benjamin"
assert student["voice_id"] is None, "Do not replace the approved local Benjamin reference with a provider ID"
for name in ("Naya", "Max", "Monsieur Frais", "Elias"):
    entry = characters[name]
    assert entry["voice_id"], f"{name} has no registered voice_id"
    assert entry.get("production_enabled") is False, f"{name} must remain test-only"
    assert entry.get("asset_status") == "provider_reference_only", f"{name} archive state must remain explicit"
portability = data["voice_portability"]
assert portability["new_character_voices_enabled_for_production"] is False
assert portability["production_default"].startswith("Student Hustler")
assert portability["voice_model_weights_exported"] is False
assert portability["audio_samples_archived_in_repository"] is False
print("PASS: four character voice IDs registered; test voices blocked from production; Benjamin production path preserved.")
