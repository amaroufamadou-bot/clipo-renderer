import unittest
from pathlib import Path
from PIL import Image
from motion_scene import CHARACTER_PORTRAITS, draw_supporting_character

ROOT = Path(__file__).resolve().parents[1]

class CharacterPortraitTests(unittest.TestCase):
    def test_all_secondary_portraits_are_local_valid_jpegs(self):
        self.assertEqual(set(CHARACTER_PORTRAITS), {"naya", "max", "monsieur_frais", "elias"})
        for character_id, (relative, _label) in CHARACTER_PORTRAITS.items():
            with self.subTest(character=character_id):
                path = ROOT / relative
                self.assertTrue(path.is_file(), f"Missing portrait for {character_id}")
                with Image.open(path) as image:
                    self.assertEqual(image.format, "JPEG")
                    self.assertGreaterEqual(image.width, 512)
                    self.assertGreaterEqual(image.height, 512)

    def test_unknown_character_id_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "Unknown supporting character_id"):
            draw_supporting_character(None, "student_hustler")

if __name__ == "__main__":
    unittest.main()
