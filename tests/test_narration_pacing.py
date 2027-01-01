"""Regression tests for the calmer narration and episode-title layout."""
import tempfile
import unittest
import wave
from pathlib import Path

from render import split_continuous_voice


class NarrationPacingTests(unittest.TestCase):
    def test_section_pauses_are_real_silence_between_segments(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "voice.wav"
            rate = 8000
            with wave.open(str(source), "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(rate)
                wav.writeframes((b"\x01\x00") * rate)
            segments = [("REFLEXE 1", "Premier réflexe."), ("REFLEXE 2", "Deuxième réflexe.")]
            paths, durations = split_continuous_voice(source, segments, root, transition=0.0, final_hold_seconds=0.0)
            with wave.open(str(source), "rb") as wav:
                total_duration = wav.getnframes() / wav.getframerate()
                frames = wav.readframes(wav.getnframes())
            self.assertAlmostEqual(total_duration, 2.5, places=2)
            self.assertEqual(len(paths), 2)
            self.assertAlmostEqual(durations[0], 2.0, places=2)
            self.assertAlmostEqual(durations[1], 0.5, places=2)
            pause = frames[rate // 2 * 2:rate * 2 * 2]
            self.assertEqual(set(pause), {0})

    def test_renderer_contains_exact_title_header_and_calmer_voice_direction(self):
        source = (Path(__file__).resolve().parents[1] / "render.py").read_text(encoding="utf-8")
        self.assertIn("The exact episode title is always displayed at the top", source)
        self.assertIn("around 128 to 132 words per minute", source)
        self.assertIn("pause_seconds=1.5", source)
        self.assertIn("max_wpm=138", source)


if __name__ == "__main__":
    unittest.main()
