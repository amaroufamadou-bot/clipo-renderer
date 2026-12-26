import unittest

from scripts.format_long_form import FILTER, update_metadata
from pathlib import Path
import json
import tempfile


class LongFormLandscapeTests(unittest.TestCase):
    def test_filter_creates_full_hd_landscape_canvas(self):
        self.assertIn("scale=1920:1080", FILTER)
        self.assertIn("overlay=(W-w)/2:(H-h)/2", FILTER)
        self.assertIn("format=yuv420p", FILTER)

    def test_metadata_marks_youtube_landscape_output(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "metadata.json"
            path.write_text(json.dumps({"title": "Test"}), encoding="utf-8")
            result = update_metadata(path)
            self.assertEqual(result["resolution"], "1920x1080")
            self.assertEqual(result["aspect_ratio"], "16:9")
            self.assertIn("long-form", result["format"].lower())


if __name__ == "__main__":
    unittest.main()
