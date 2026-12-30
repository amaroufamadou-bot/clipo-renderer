import math
import unittest

from render import next_voice_atempo


class VoicePacingTests(unittest.TestCase):
    def test_voice_pace_under_target_does_not_slow_further(self):
        self.assertIsNone(next_voice_atempo(0.85, 139.9))

    def test_fast_voice_gets_an_adaptive_pitch_preserving_slowdown(self):
        speed = next_voice_atempo(0.85, 151.2)
        self.assertIsNotNone(speed)
        self.assertLess(speed, 0.85)
        self.assertGreaterEqual(speed, 0.65)
        self.assertAlmostEqual(speed, 0.763, places=3)

    def test_slowdown_never_goes_below_minimum_atempo(self):
        self.assertEqual(next_voice_atempo(0.65, 300.0), 0.65)

    def test_invalid_pacing_values_are_rejected(self):
        for values in ((True, 150.0), (0.85, math.inf), (0.4, 150.0),
                       (0.85, 0.0), (0.85, 150.0, -1.0)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                next_voice_atempo(*values)


if __name__ == "__main__":
    unittest.main()
