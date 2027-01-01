import json
import tempfile
import unittest
from pathlib import Path
from scripts.check_character_visual_references import validate

ROOT = Path(__file__).resolve().parents[1]

class CharacterVisualReferenceTests(unittest.TestCase):
    def test_saved_visual_references_and_voice_bindings_pass(self):
        data = validate(ROOT)
        self.assertEqual(set(data["characters"]), {"naya", "max", "monsieur_frais", "elias"})

    def test_student_hustler_remains_immutable(self):
        data = validate(ROOT)
        self.assertTrue(data["student_hustler"]["unchanged"])
        self.assertEqual(data["student_hustler"]["voice"], "Benjamin")

    def test_secondary_characters_remain_disabled(self):
        data = validate(ROOT)
        self.assertFalse(data["production_policy"]["secondary_characters_enabled"])
        for character in data["characters"].values():
            self.assertFalse(character["visual"]["approval_required"])
            self.assertFalse(character["visual"]["production_ready"])

    def test_voice_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()
            refs = json.loads((ROOT / "config/character-visual-references.json").read_text())
            cast = json.loads((ROOT / "config/character-cast.json").read_text())
            refs["characters"]["max"]["voice"]["voice_id"] = refs["characters"]["naya"]["voice"]["voice_id"]
            (root / "config/character-visual-references.json").write_text(json.dumps(refs))
            (root / "config/character-cast.json").write_text(json.dumps(cast))
            with self.assertRaisesRegex(ValueError, "Voice-to-character binding mismatch"):
                validate(root)

if __name__ == "__main__":
    unittest.main()
