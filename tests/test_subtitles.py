import tempfile
import unittest
from pathlib import Path

from render import SUBTITLE_DESCRIPTION, ass_stamp, write_ass_subtitles


class NativeSubtitleTests(unittest.TestCase):
    def test_ass_timestamp_uses_centiseconds(self):
        self.assertEqual(ass_stamp("00:00:02,349"), "0:00:02.34")

    def test_published_metadata_matches_bottom_safe_zone_style(self):
        self.assertIn("adaptive 72px", SUBTITLE_DESCRIPTION)
        self.assertIn("semi-opaque dark backing", SUBTITLE_DESCRIPTION)
        self.assertIn("110px left margin", SUBTITLE_DESCRIPTION)
        self.assertIn("380px right-side mascot exclusion gutter", SUBTITLE_DESCRIPTION)
        self.assertIn("250px bottom safe margin", SUBTITLE_DESCRIPTION)
        self.assertNotIn("94px centered", SUBTITLE_DESCRIPTION)
        self.assertNotIn("one word at a time", SUBTITLE_DESCRIPTION)

    def test_ass_file_declares_portrait_play_resolution(self):
        cues = ["1", "00:00:00,000 --> 00:00:01,250", "Une phrase courte", ""]
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "captions.ass"
            write_ass_subtitles(cues, target)
            content = target.read_text(encoding="utf-8")
        self.assertIn("PlayResX: 1080", content)
        self.assertIn("PlayResY: 1920", content)
        self.assertIn("Style: Default,DejaVu Sans,72", content)
        self.assertIn(",2,110,380,250,1", content)
        self.assertIn("Dialogue: 0,0:00:00.00,0:00:01.25,Default,,110,380,250,,", content)
        self.assertIn("Une phrase courte", content)
        self.assertIn("WrapStyle: 0", content)

    def test_long_outro_caption_wraps_inside_safe_width(self):
        cues = ["1", "00:00:43,115 --> 00:00:44,747", "Follow Wealth Factory for", ""]
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "captions.ass"
            write_ass_subtitles(cues, target)
            content = target.read_text(encoding="utf-8")
        self.assertIn(r"{\fs56}Follow Wealth\NFactory for", content)
        self.assertIn(",110,380,250,,", content)
        self.assertNotIn("\\x0c", content)
        self.assertIn(r"{\\fs56}", content)


if __name__ == "__main__":
    unittest.main()
