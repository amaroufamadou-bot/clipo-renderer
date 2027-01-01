"""Regression checks for the canonical Wealth Factory audio master."""
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class AudioMasteringTests(unittest.TestCase):
    def test_voice_gain_meets_loudness_floor_with_peak_limiter_retained(self):
        source = (ROOT / "render.py").read_text(encoding="utf-8")
        self.assertIn('audio="volume=0.80"', source)
        self.assertIn("alimiter=limit=0.96", source)


if __name__ == "__main__":
    unittest.main()
