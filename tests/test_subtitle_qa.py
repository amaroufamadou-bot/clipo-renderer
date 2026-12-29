import tempfile
import unittest
from pathlib import Path

from scripts.verify_video import parse_srt


class SubtitleQATests(unittest.TestCase):
    def parse(self, body, duration=5.0):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "subtitles.srt"
            path.write_text(body, encoding="utf-8")
            return parse_srt(path, duration)

    def test_accepts_ordered_non_overlapping_short_cues(self):
        report = self.parse(
            "1\n00:00:00,000 --> 00:00:01,000\nConstruire son épargne\n\n"
            "2\n00:00:01,000 --> 00:00:02,200\nCommence par automatiser\n"
        )
        self.assertTrue(report["ok"], report["detail"])
        self.assertEqual(report["cues"], 2)

    def test_rejects_overlapping_cues(self):
        report = self.parse(
            "1\n00:00:00,000 --> 00:00:01,200\nConstruire son épargne\n\n"
            "2\n00:00:01,000 --> 00:00:02,000\nAutomatise le virement\n"
        )
        self.assertFalse(report["ok"])
        self.assertIn("overlap", report["detail"])

    def test_rejects_oversized_mobile_caption(self):
        report = self.parse(
            "1\n00:00:00,000 --> 00:00:02,000\n"
            "Une phrase beaucoup trop longue pour un sous-titre lisible sur téléphone\n"
        )
        self.assertFalse(report["ok"])
        self.assertIn("oversized", report["detail"])

    def test_rejects_empty_caption(self):
        report = self.parse("1\n00:00:00,000 --> 00:00:01,000\n")
        self.assertFalse(report["ok"])

    def test_detects_missing_words_from_scene_narration(self):
        from scripts.verify_video import subtitle_word_coverage
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "subtitles.srt"
            path.write_text(
                "1\\n00:00:00,000 --> 00:00:01,000\\nPas à chercher\\n",
                encoding="utf-8",
            )
            ok, detail = subtitle_word_coverage(path, [{"narration": "Pas à chercher du rendement."}])
        self.assertFalse(ok)
        self.assertIn("rendement", detail)

    def test_rejects_cue_after_video_duration(self):
        report = self.parse("1\n00:00:04,500 --> 00:00:05,500\nFin de la vidéo\n", 5.0)
        self.assertFalse(report["ok"])


if __name__ == "__main__":
    unittest.main()
