import tempfile
import unittest
import wave
from pathlib import Path

from render import split_continuous_voice


class VoicePacingTests(unittest.TestCase):
    def make_voice(self, path, seconds=10, sample_rate=1000):
        with wave.open(str(path), "wb") as target:
            target.setnchannels(1)
            target.setsampwidth(2)
            target.setframerate(sample_rate)
            target.writeframes(b"\x01\x00" * seconds * sample_rate)

    def test_editorial_pauses_extend_the_single_master_waveform(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "voice.wav"
            self.make_voice(source)
            segments = [("HOOK", "one two"), ("EXPLICATION", "three four"), ("CTA", "five six")]

            paths, durations = split_continuous_voice(
                source, segments, root, transition=0.24, pause_seconds=1.3
            )

            with wave.open(str(source), "rb") as result:
                effective_duration = result.getnframes() / result.getframerate()
                frames = result.readframes(result.getnframes())

            self.assertEqual(len(paths), 3)
            self.assertAlmostEqual(effective_duration, 13.9, places=2)
            self.assertAlmostEqual(sum(durations) - 2 * 0.24, effective_duration, places=2)
            self.assertEqual(frames[3333 * 2:(3333 + 1300) * 2], b"\x00" * 1300 * 2)
            second_pause_start = 6667 + 1300
            self.assertEqual(
                frames[second_pause_start * 2:(second_pause_start + 1300) * 2],
                b"\\x00" * 1300 * 2,
            )
            final_pause_start = 10000 + 2600
            self.assertEqual(
                frames[final_pause_start * 2:(final_pause_start + 1300) * 2],
                b"\\x00" * 1300 * 2,
            )

    def test_invalid_editorial_pause_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "voice.wav"
            self.make_voice(source)
            with self.assertRaises(ValueError):
                split_continuous_voice(
                    source, [("HOOK", "one two"), ("CTA", "three four")],
                    root, pause_seconds=3.1
                )


if __name__ == "__main__":
    unittest.main()
