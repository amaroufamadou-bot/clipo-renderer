import unittest

from scripts.verify_video import brightness_gate, determine_status, pale_palette_gate, scene_narration_pace_gate


class PostRenderQualityGateTests(unittest.TestCase):
    def test_all_measurable_checks_must_pass(self):
        checks = [{"status": "PASS"}, {"status": "PASS"}]
        self.assertEqual(determine_status(100, checks), "PASS")

    def test_one_failed_quality_check_blocks_even_a_high_score(self):
        checks = [{"status": "PASS"}, {"status": "FAIL"}]
        self.assertEqual(determine_status(99, checks), "FAIL")

    def test_review_score_never_becomes_pass(self):
        checks = [{"status": "PASS"}]
        self.assertEqual(determine_status(72, checks), "REVIEW")

    def test_missing_checks_cannot_pass(self):
        self.assertEqual(determine_status(100, []), "FAIL")

    def test_underexposed_video_fails_brightness_gate(self):
        self.assertFalse(brightness_gate(28.0))

    def test_phone_readable_video_passes_brightness_gate(self):
        self.assertTrue(brightness_gate(42.0))

    def test_brief_pale_documentary_shot_does_not_fail_brand_gate(self):
        frames = [
            {"forbidden_palette_share": {"cream": 0.02, "beige": 0.02}},
            {"forbidden_palette_share": {"cream": 0.34}},
            {"forbidden_palette_share": {"mint": 0.02}},
            {"forbidden_palette_share": {"tan": 0.03}},
        ]
        ok, _ = pale_palette_gate(frames)
        self.assertTrue(ok)

    def test_mild_documentary_palette_variation_stays_within_tolerance(self):
        frames = [
            {"forbidden_palette_share": {"cream": 0.26}},
            {"forbidden_palette_share": {"beige": 0.26}},
            {"forbidden_palette_share": {"mint": 0.26}},
        ]
        ok, detail = pale_palette_gate(frames)
        self.assertTrue(ok, detail)

    def test_sustained_pale_palette_fails_brand_gate(self):
        frames = [
            {"forbidden_palette_share": {"cream": 0.18, "beige": 0.12}},
            {"forbidden_palette_share": {"cream": 0.20, "mint": 0.10}},
            {"forbidden_palette_share": {"beige": 0.18, "tan": 0.12}},
        ]
        ok, _ = pale_palette_gate(frames)
        self.assertFalse(ok)

    def test_missing_frame_samples_fail_brand_gate(self):
        self.assertFalse(pale_palette_gate([])[0])

    def test_narration_pace_accepts_clear_deliberate_speech(self):
        scenes = [
            {"scene_id": "scene-001", "narration": "Voici une explication simple de ton budget.", "duration_seconds": 3.0},
            {"scene_id": "scene-002", "narration": "Tu peux avancer étape par étape.", "duration_seconds": 2.8},
        ]
        self.assertTrue(scene_narration_pace_gate(scenes)[0])

    def test_narration_pace_rejects_rushed_scene(self):
        scenes = [
            {"scene_id": "scene-001", "narration": "Voici une explication simple de ton budget.", "duration_seconds": 1.0},
        ]
        ok, detail = scene_narration_pace_gate(scenes)
        self.assertFalse(ok)
        self.assertIn("words/min", detail)

    def test_narration_pace_uses_voice_duration_not_visual_scene_duration(self):
        scenes = [{
            "scene_id": "scene-001",
            "narration": "Voici une explication simple de ton budget.",
            "duration_seconds": 10.0,
            "voice_duration_seconds": 1.0,
        }]
        ok, detail = scene_narration_pace_gate(scenes)
        self.assertFalse(ok)
        self.assertIn("words/min", detail)

    def test_narration_pace_rejects_missing_duration(self):
        scenes = [{"scene_id": "scene-001", "narration": "Une phrase sans durée."}]
        self.assertFalse(scene_narration_pace_gate(scenes)[0])

    def test_narration_pace_rejects_empty_manifest(self):
        self.assertFalse(scene_narration_pace_gate([])[0])


if __name__ == "__main__":
    unittest.main()
