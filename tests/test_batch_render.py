import unittest
from unittest.mock import patch
from types import SimpleNamespace

from scripts.render_batch import validate_srt, validate_video_decode


class SubtitleGroupingValidationTests(unittest.TestCase):
    def test_accepts_grouped_three_to_four_word_captions(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as folder:
            path = Path(folder) / "captions.srt"
            path.write_text(
                "1\n00:00:00,000 --> 00:00:01,000\n"
                "Revenue is\n\n"
                "2\n00:00:01,000 --> 00:00:02,000\n"
                "not profit\n\n"
                "3\n00:00:02,000 --> 00:00:03,000\n"
                "until costs\n\n"
                "4\n00:00:03,000 --> 00:00:04,000\n"
                "are\n\n"
                "5\n00:00:04,000 --> 00:00:05,000\n"
                "subtracted\n\n",
                encoding="utf-8",
            )
            validate_srt(path, 5.0, "Revenue is not profit until costs are subtracted")

    def test_rejects_oversized_caption_groups(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as folder:
            path = Path(folder) / "captions.srt"
            path.write_text(
                "1\n00:00:00,000 --> 00:00:01,000\n"
                "This caption contains five words\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(SystemExit, "entre 1 et 4 mots"):
                validate_srt(path, 2.0, "This caption contains five words")


class VideoDecodeValidationTests(unittest.TestCase):
    @patch("scripts.render_batch.subprocess.run")
    def test_accepts_a_fully_decodable_video(self, run):
        run.return_value = SimpleNamespace(returncode=0, stdout="")
        validate_video_decode("sample.mp4", 1)
        args = run.call_args.args[0]
        self.assertIn("-xerror", args)
        self.assertIn("sample.mp4", args)
        self.assertEqual(args[-3:], ["-f", "null", "-"])

    @patch("scripts.render_batch.subprocess.run")
    def test_rejects_a_video_with_decode_errors(self, run):
        run.return_value = SimpleNamespace(
            returncode=1,
            stdout="corrupt packet\ninvalid frame",
        )
        with self.assertRaisesRegex(SystemExit, "flux audio/vidéo illisible"):
            validate_video_decode("broken.mp4", 2)


if __name__ == "__main__":
    unittest.main()
