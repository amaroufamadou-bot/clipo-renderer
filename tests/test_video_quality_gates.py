import unittest

from scripts.verify_video import brightness_gate, determine_status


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


if __name__ == "__main__":
    unittest.main()
