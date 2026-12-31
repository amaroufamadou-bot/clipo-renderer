import math
import unittest
from pathlib import Path

from render import (
    NATIVE_MAX_TOKEN_MULTIPLIER,
    adaptive_native_min_tokens,
    native_max_tokens_for_pace,
    native_min_tokens_for_pace,
)


class NativeGenerationBudgetTests(unittest.TestCase):
    def test_synthesis_passes_the_hard_ceiling_to_voxcpm(self):
        source = (Path(__file__).resolve().parents[1] / "render.py").read_text(encoding="utf-8")
        self.assertIn("max_len=max_native_tokens", source)
        self.assertIn("MAX_MODEL_GENERATIONS_PER_NATIVE_TAKE = 1", source)

    def test_hard_ceiling_is_bounded_to_one_and_a_half_minimum_floors(self):
        for words in (1, 20, 72, 172, 300):
            with self.subTest(words=words):
                minimum = native_min_tokens_for_pace(words)
                maximum = native_max_tokens_for_pace(words)
                self.assertGreater(maximum, minimum)
                self.assertLessEqual(maximum, math.ceil(minimum * NATIVE_MAX_TOKEN_MULTIPLIER))

    def test_hard_ceiling_contains_the_largest_adaptive_retry(self):
        for words in (20, 72, 172):
            base = native_min_tokens_for_pace(words)
            ceiling = native_max_tokens_for_pace(words)
            retry_floor = adaptive_native_min_tokens(base, measured_wpm=150.0)
            self.assertLessEqual(retry_floor, ceiling)

    def test_generation_ceiling_scales_with_script_length(self):
        self.assertGreater(native_max_tokens_for_pace(172), native_max_tokens_for_pace(86))

    def test_empty_script_is_rejected(self):
        with self.assertRaises(ValueError):
            native_max_tokens_for_pace(0)


if __name__ == "__main__":
    unittest.main()
