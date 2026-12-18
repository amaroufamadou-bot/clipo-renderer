import unittest

from scripts.verify_video import true_peak_within_limit


class TruePeakGateTests(unittest.TestCase):
    def test_rejects_peak_above_configured_minus_1_5_dbtp_ceiling(self):
        self.assertFalse(true_peak_within_limit(-1.4, -1.5))

    def test_accepts_peak_at_or_below_configured_ceiling(self):
        self.assertTrue(true_peak_within_limit(-1.5, -1.5))
        self.assertTrue(true_peak_within_limit(-2.0, -1.5))


if __name__ == "__main__":
    unittest.main()
