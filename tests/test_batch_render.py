import unittest
from unittest.mock import patch
from types import SimpleNamespace

from scripts.render_batch import validate_video_decode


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
