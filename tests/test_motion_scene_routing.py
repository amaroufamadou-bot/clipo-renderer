import unittest

from render import should_use_motion_scene


class MotionSceneRoutingTests(unittest.TestCase):
    def test_savings_topic_uses_dedicated_scenes_even_with_editorial_style(self):
        self.assertTrue(should_use_motion_scene("editorial", True, None))

    def test_savings_topic_does_not_fall_back_to_generic_editorial_cards(self):
        self.assertTrue(should_use_motion_scene("navy-gold", True, None))

    def test_non_savings_editorial_keeps_its_selected_style(self):
        self.assertFalse(should_use_motion_scene("editorial", False, None))

    def test_explicit_explainer_style_uses_motion_scenes(self):
        self.assertTrue(should_use_motion_scene("explainer-2d", False, None))

    def test_external_video_footage_keeps_its_own_render_path(self):
        self.assertFalse(should_use_motion_scene("editorial", True, "licensed.mp4"))


if __name__ == "__main__":
    unittest.main()
