import tempfile
import unittest
from pathlib import Path

from render import ass_stamp, subtitle_timeline_durations, write_ass_subtitles


class NativeSubtitleTests(unittest.TestCase):

    def test_subtitle_timeline_does_not_double_count_visual_crossfades(self):
        clip_durations = [1.12, 1.24, 1.12]
        timeline = subtitle_timeline_durations(clip_durations, transition=0.24)
        self.assertEqual(timeline, [1.0, 1.0, 1.0])
        self.assertAlmostEqual(sum(timeline), 3.0)

    def test_ass_timestamp_uses_centiseconds(self):
        self.assertEqual(ass_stamp("00:00:02,349"), "0:00:02.34")

    def test_ass_file_declares_portrait_play_resolution(self):
        cues = ["1", "00:00:00,000 --> 00:00:01,250", "Une phrase courte", ""]
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "captions.ass"
            write_ass_subtitles(cues, target)
            content = target.read_text(encoding="utf-8")
        self.assertIn("PlayResX: 1080", content)
        self.assertIn("PlayResY: 1920", content)
        self.assertIn("Style: Default,DejaVu Sans,54", content)
        self.assertIn("Dialogue: 0,0:00:00.00,0:00:01.25", content)
        self.assertIn("Une phrase courte", content)
        self.assertIn(",1,4,1,2,70,70,330,1", content)


if __name__ == "__main__":
    unittest.main()
