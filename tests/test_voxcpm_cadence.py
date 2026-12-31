"""Regression tests for bounded VoxCPM2 synthesis and duration-aware cadence."""
import unittest
from pathlib import Path

from render import (
    adaptive_native_min_tokens,
    minimum_native_wpm_for_duration,
    narration_pace_with_hold_is_acceptable,
)


class VoxCPMCadenceBudgetTests(unittest.TestCase):
    def test_long_narration_minimum_pace_respects_75_second_budget(self):
        required = minimum_native_wpm_for_duration(172)
        self.assertAlmostEqual(required, 172 * 60 / (75.0 - 1.3), places=3)
        self.assertGreater(required, 140.0)

    def test_shorter_narration_keeps_the_existing_minimum_pace(self):
        self.assertEqual(minimum_native_wpm_for_duration(100), 125.0)

    def test_valid_speech_and_end_card_hold_fit_the_budget(self):
        self.assertTrue(narration_pace_with_hold_is_acceptable(172, 72.0, 1.3, 75.0))

    def test_speech_that_overflows_with_end_card_hold_is_rejected(self):
        self.assertFalse(narration_pace_with_hold_is_acceptable(172, 74.0, 1.3, 75.0))

    def test_adaptive_retry_can_correct_a_slow_first_take(self):
        base = 453
        adjusted = adaptive_native_min_tokens(base, measured_wpm=100.0, target_wpm=142.0)
        self.assertLess(adjusted, base)
        self.assertAlmostEqual(adjusted, 319, delta=1)

    def test_native_synthesis_has_no_hidden_internal_retry_loop(self):
        source = (Path(__file__).resolve().parents[1] / "render.py").read_text(encoding="utf-8")
        self.assertIn("MAX_NATIVE_TAKES = 2", source)
        self.assertIn("MAX_MODEL_GENERATIONS_PER_NATIVE_TAKE = 1", source)
        self.assertIn("retry_badcase=False,retry_badcase_max_times=MAX_MODEL_GENERATIONS_PER_NATIVE_TAKE", source)
        self.assertNotIn("retry_badcase=True", source)


if __name__ == "__main__":
    unittest.main()
