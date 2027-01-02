"""Regression tests for bounded VoxCPM2 synthesis and duration-aware cadence."""
import math
import tempfile
import unittest
import wave
from pathlib import Path

from render import (
    adaptive_native_min_tokens,
    editorial_section_pause_count,
    final_video_duration_from_segments,
    minimum_native_wpm_for_duration,
    native_min_tokens_for_pace,
    narration_pace_with_hold_is_acceptable,
    scene_narration_pace_is_acceptable,
    split_continuous_voice,
)


class VoxCPMCadenceBudgetTests(unittest.TestCase):
    def test_short_form_budget_includes_editorial_pauses_and_final_hold(self):
        segments = [("HOOK", "one two"), ("CONTEXT", "three four"), ("CONTEXT", "five six"), ("CTA", "seven eight")]
        self.assertEqual(editorial_section_pause_count(segments), 2)
        self.assertAlmostEqual(minimum_native_wpm_for_duration(137, section_pause_count=2), 108.9, places=1)
        self.assertTrue(narration_pace_with_hold_is_acceptable(137, 137*60/130, 1.5, 80.0, 6))
        self.assertGreater(minimum_native_wpm_for_duration(172, section_pause_count=6), 138.0)

    def test_continuous_voice_adds_pauses_only_between_editorial_roles(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "master.wav"
            with wave.open(str(source), "wb") as dst:
                dst.setnchannels(1); dst.setsampwidth(2); dst.setframerate(8000)
                dst.writeframes(bytes(8000 * 9 * 2))
            segments = [("HOOK", "one two"), ("CONTEXT", "three four"), ("CONTEXT", "five six")]
            paths, durations = split_continuous_voice(source, segments, folder, final_hold_seconds=0, pause_seconds=1.5)
            with wave.open(str(source), "rb") as src:
                self.assertAlmostEqual(src.getnframes() / src.getframerate(), 10.5, places=2)
            self.assertEqual(len(paths), 3)
            self.assertAlmostEqual(sum(durations), 10.5, places=2)

    def test_short_narration_allows_natural_slow_delivery_within_duration_budget(self):
        self.assertEqual(minimum_native_wpm_for_duration(100), 100.0)
        self.assertTrue(narration_pace_with_hold_is_acceptable(100, 100*60/105, 1.5, 80.0))
        self.assertFalse(narration_pace_with_hold_is_acceptable(100, 95.0, 1.5, 80.0))

    def test_valid_speech_and_end_card_hold_fit_the_budget(self):
        self.assertTrue(narration_pace_with_hold_is_acceptable(172, 75.0, 1.5, 80.0, 0))

    def test_speech_that_overflows_with_end_card_hold_is_rejected(self):
        self.assertFalse(narration_pace_with_hold_is_acceptable(172, 79.0, 1.5, 80.0, 0))

    def test_scene_gate_allows_natural_phrase_variation_below_65_wpm(self):
        phrase = "Cette marge montre la part des ventes conservée."
        accepted, detail = scene_narration_pace_is_acceptable(
            [("EXPLICATION", phrase)], [len(phrase.split()) * 60 / 63.7]
        )
        self.assertTrue(accepted, detail)

    def test_scene_gate_still_rejects_unintelligibly_slow_phrase(self):
        phrase = "Cette marge montre la part des ventes conservée."
        accepted, detail = scene_narration_pace_is_acceptable(
            [("EXPLICATION", phrase)], [len(phrase.split()) * 60 / 38]
        )
        self.assertFalse(accepted)

    def test_crossfade_overlap_is_removed_before_final_duration_gate(self):
        self.assertAlmostEqual(final_video_duration_from_segments([10.0, 10.0, 10.0], 0.24), 29.52, places=2)

    def test_first_take_token_floor_uses_measured_172_word_calibration(self):
        self.assertEqual(native_min_tokens_for_pace(172), 406)

    def test_adaptive_retry_can_correct_a_slow_first_take(self):
        base = 453
        adjusted = adaptive_native_min_tokens(base, measured_wpm=100.0, target_wpm=130.0)
        self.assertLess(adjusted, base)
        self.assertEqual(adjusted, math.ceil(base * min(1.25, max(0.75, math.sqrt(100.0 / 130.0)))))

    def test_native_synthesis_has_no_hidden_internal_retry_loop(self):
        source = (Path(__file__).resolve().parents[1] / "render.py").read_text(encoding="utf-8")
        self.assertIn("MAX_NATIVE_TAKES = 4", source)
        self.assertIn("MAX_MODEL_GENERATIONS_PER_NATIVE_TAKE = 1", source)
        self.assertIn("retry_badcase=False,retry_badcase_max_times=MAX_MODEL_GENERATIONS_PER_NATIVE_TAKE", source)
        self.assertNotIn("retry_badcase=True", source)

    def test_final_duration_gate_uses_crossfade_corrected_timeline_and_canonical_hold(self):
        source = (Path(__file__).resolve().parents[1] / "render.py").read_text(encoding="utf-8")
        self.assertIn("FINAL_HOLD_SECONDS = 1.5", source)
        self.assertIn("transition=0.0", source)
        self.assertIn("final_duration=final_video_duration_from_segments(durations,transition=transition)", source)
        self.assertIn("if final_duration>MAX_RAW_NARRATION_SECONDS", source)
        self.assertNotIn("if raw>75", source)


if __name__ == "__main__":
    unittest.main()
