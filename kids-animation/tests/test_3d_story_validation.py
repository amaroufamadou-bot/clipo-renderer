import copy
import json
import unittest
from pathlib import Path

from story_validation import validate_story

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "leo-mia-first-episode.json"


class ThreeDStoryValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.story = json.loads(EXAMPLE.read_text(encoding="utf-8"))

    def test_full_episode_is_valid_and_has_exact_timeline(self):
        scenes = validate_story(self.story)
        self.assertEqual(len(scenes), 10)
        self.assertEqual(sum(scene["duration_seconds"] for scene in scenes), 300)
        self.assertEqual(self.story["genre"], "horror_adventure")
        self.assertEqual(self.story["target_age"], "8-12")
        self.assertTrue(all(scene["duration_seconds"] == 30 for scene in scenes))

    def test_rejects_short_final_episode(self):
        story = copy.deepcopy(self.story)
        story["duration_seconds"] = 299
        with self.assertRaisesRegex(ValueError, "300"):
            validate_story(story)

    def test_rejects_unsupported_animal_and_action(self):
        story = copy.deepcopy(self.story)
        story["scenes"][0]["characters"][0]["animal"] = "dragon"
        with self.assertRaisesRegex(ValueError, "animal"):
            validate_story(story)
        story = copy.deepcopy(self.story)
        story["scenes"][0]["characters"][0]["action"] = "fly"
        with self.assertRaisesRegex(ValueError, "action"):
            validate_story(story)

    def test_rejects_missing_character_and_bad_color(self):
        story = copy.deepcopy(self.story)
        story["scenes"][0]["characters"][0]["name"] = ""
        with self.assertRaisesRegex(ValueError, "name"):
            validate_story(story)
        story = copy.deepcopy(self.story)
        story["scenes"][0]["characters"][0]["color"] = "#GGGGGG"
        with self.assertRaisesRegex(ValueError, "RRGGBB"):
            validate_story(story)

    def test_rejects_scene_duration_mismatch(self):
        story = copy.deepcopy(self.story)
        story["scenes"][0]["duration_seconds"] += 1
        with self.assertRaisesRegex(ValueError, "add up"):
            validate_story(story)

    def test_rejects_invalid_positions_and_speeds(self):
        story = copy.deepcopy(self.story)
        story["scenes"][0]["characters"][0]["x"] = 1.1
        with self.assertRaisesRegex(ValueError, "position"):
            validate_story(story)
        story = copy.deepcopy(self.story)
        story["scenes"][0]["characters"][0]["speed"] = 0
        with self.assertRaisesRegex(ValueError, "speed"):
            validate_story(story)


if __name__ == "__main__":
    unittest.main()
