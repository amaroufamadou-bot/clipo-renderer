import json
import tempfile
import unittest
from pathlib import Path
from scripts.check_character_cast import load_cast, validate_dialogue

class CharacterCastTests(unittest.TestCase):
    def setUp(self):
        self.data=json.loads(Path("config/character-cast.json").read_text(encoding="utf-8"))
    def test_student_hustler_keeps_original_face_and_benjamin(self):
        student=self.data["characters"]["student_hustler"]
        self.assertEqual(student["voice_identity"]["voice_name"],"Benjamin")
        self.assertEqual(student["voice_identity"]["voice_id"],None)
        self.assertEqual(student["visual_identity"]["face_lock"],"immutable_approved_original")
    def test_each_secondary_voice_is_unique(self):
        ids=[self.data["characters"][k]["voice_identity"]["voice_id"] for k in ("naya","max","monsieur_frais","elias")]
        self.assertEqual(len(ids),len(set(ids)))
    def test_test_characters_cannot_enter_production(self):
        with self.assertRaises(ValueError):
            validate_dialogue(self.data,[{"character_id":"naya","text":"Bonjour"}])

    def test_each_secondary_character_resolves_to_its_own_voice_in_test_mode(self):
        expected={"naya":"2mKBTbY0l488i1XZBHuM","max":"IcwCKufwWtWEBFbnNWbF",
                  "monsieur_frais":"33ritDQDbehrbmfcJgxF","elias":"MLSP9AmMu35LPluu0Mpu"}
        for character_id,voice_id in expected.items():
            with self.subTest(character=character_id):
                resolved=validate_dialogue(self.data,[{"character_id":character_id,"text":"Une phrase de test."}],allow_test=True)
                self.assertEqual(resolved[0]["character_id"],character_id)
                self.assertEqual(resolved[0]["voice_id"],voice_id)
    def test_student_hustler_dialogue_resolves_only_to_benjamin(self):
        resolved=validate_dialogue(self.data,[{"character_id":"student_hustler","text":"Bonjour"}])
        self.assertEqual(resolved[0]["character_id"],"student_hustler")
        self.assertIsNone(resolved[0]["voice_id"])
    def test_unknown_speaker_fails_closed(self):
        with self.assertRaises(ValueError):
            validate_dialogue(self.data,[{"character_id":"unknown","text":"Bonjour"}])
    def test_cross_voice_assignment_is_rejected(self):
        changed=json.loads(json.dumps(self.data))
        changed["characters"]["naya"]["voice_identity"]["voice_id"]=changed["characters"]["max"]["voice_identity"]["voice_id"]
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"cast.json"; path.write_text(json.dumps(changed),encoding="utf-8")
            with self.assertRaises(ValueError): load_cast(path)

if __name__=="__main__": unittest.main()
