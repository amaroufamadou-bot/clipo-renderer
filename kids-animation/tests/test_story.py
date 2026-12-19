import copy
import json
import unittest
from pathlib import Path

from render_story import frame, validate

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "leo-shares.json"


class StoryValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.story = json.loads(EXAMPLE.read_text(encoding="utf-8"))

    def test_example_story_is_valid(self):
        scenes = validate(self.story)
        self.assertEqual(len(scenes), 6)

    def test_duration_must_be_five_to_ten_minutes(self):
        story = copy.deepcopy(self.story)
        story["duration_seconds"] = 299
        with self.assertRaisesRegex(ValueError, "300"):
            validate(story)

    def test_scene_durations_must_match_story_duration(self):
        story = copy.deepcopy(self.story)
        story["scenes"][0]["duration_seconds"] = 59
        with self.assertRaisesRegex(ValueError, "add up"):
            validate(story)

    def test_action_must_be_supported(self):
        story = copy.deepcopy(self.story)
        story["scenes"][0]["characters"][0]["action"] = "fly"
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            validate(story)

    def test_color_must_be_hex_rgb(self):
        story = copy.deepcopy(self.story)
        story["scenes"][0]["characters"][0]["color"] = "orange"
        with self.assertRaisesRegex(ValueError, "RRGGBB"):
            validate(story)

    def test_character_position_must_be_normalized(self):
        story = copy.deepcopy(self.story)
        story["scenes"][0]["characters"][0]["x"] = 1.5
        with self.assertRaisesRegex(ValueError, "between 0 and 1"):
            validate(story)

    def test_resolution_must_be_valid(self):
        story = copy.deepcopy(self.story)
        story["resolution"] = [0, 1280]
        with self.assertRaisesRegex(ValueError, "resolution"):
            validate(story)

    def test_non_object_root_is_rejected(self):
        for value in (None, [], "story", 42):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "root"):
                validate(value)

    def test_invalid_speed_is_rejected(self):
        story = copy.deepcopy(self.story)
        story["scenes"][0]["characters"][0]["speed"] = 0
        with self.assertRaisesRegex(ValueError, "speed"):
            validate(story)

    def test_invalid_name_and_animal_are_rejected(self):
        story = copy.deepcopy(self.story)
        story["scenes"][0]["characters"][0]["name"] = 12
        with self.assertRaisesRegex(ValueError, "name"):
            validate(story)
        story = copy.deepcopy(self.story)
        story["scenes"][0]["characters"][0]["animal"] = "dragon"
        with self.assertRaisesRegex(ValueError, "animal"):
            validate(story)

    def test_scene_action_is_validated_and_inherited(self):
        story = copy.deepcopy(self.story)
        story["scenes"][0]["action"] = "fly"
        with self.assertRaisesRegex(ValueError, "scene action"):
            validate(story)
        story["scenes"][0]["action"] = "walk"
        del story["scenes"][0]["characters"][0]["action"]
        self.assertEqual(validate(story), story["scenes"])

    def test_frame_renderer_returns_vertical_rgb_frame(self):
        scene = self.story["scenes"][0]
        image = frame(self.story, scene, 0, 0.5, 0.5)
        self.assertEqual(image.size, (720, 1280))
        self.assertEqual(image.mode, "RGB")


if __name__ == "__main__":
    unittest.main()
