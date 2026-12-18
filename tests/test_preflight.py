import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from wealth_factory.preflight import evaluate_environment


class PreflightTests(unittest.TestCase):
    def test_complete_environment_passes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "models").mkdir()
            (root / "models/en_US-lessac-medium.onnx").write_bytes(b"model")
            (root / "models/en_US-lessac-medium.onnx.json").write_text("{}")
            fonts = root / "assets/fonts"
            fonts.mkdir(parents=True)
            (fonts / "DejaVuSans.ttf").write_bytes(b"font")
            (fonts / "DejaVuSans-Bold.ttf").write_bytes(b"font")
            checks = evaluate_environment(root, {"ffmpeg", "ffprobe"}, {"PIL", "piper"}, 5 * 1024**3)
            self.assertTrue(all(item["ok"] for item in checks))

    def test_missing_prerequisites_are_blocked(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch("wealth_factory.preflight.find_font_pair", return_value=None):
                checks = evaluate_environment(Path(temp), set(), set(), 100)
            failed = [item["name"] for item in checks if not item["ok"]]
            self.assertIn("FFmpeg", failed)
            self.assertIn("Piper TTS", failed)
            self.assertIn("Piper voice model", failed)
            self.assertIn("Font family (regular + bold)", failed)
            self.assertTrue(any("Free disk space" in name for name in failed))


if __name__ == "__main__":
    unittest.main()
