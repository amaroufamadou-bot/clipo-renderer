import array
import math
import shutil
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path

from render import build_audio_mix_filter


@unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg is required for audio-mix integration tests")
class AudioMixIntegrationTests(unittest.TestCase):
    def _rms(self, path, start_seconds, end_seconds):
        with wave.open(str(path), "rb") as source:
            channels = source.getnchannels()
            width = source.getsampwidth()
            rate = source.getframerate()
            self.assertEqual(width, 2)
            source.setpos(int(start_seconds * rate))
            frames = source.readframes(int((end_seconds - start_seconds) * rate))
        samples = array.array("h")
        samples.frombytes(frames)
        if __import__("sys").byteorder != "little":
            samples.byteswap()
        values = [sample / 32768.0 for sample in samples]
        return math.sqrt(sum(value * value for value in values) / max(1, len(values)))

    def test_music_is_ducked_during_narration_and_final_mix_is_renderable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            voice = root / "voice.wav"
            music = root / "music.wav"
            ducked = root / "ducked.wav"
            mixed = root / "mixed.wav"
            subprocess.run([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i",
                "aevalsrc=0.7*sin(2*PI*440*t)*between(t\\,2\\,4):s=48000:d=5",
                "-c:a", "pcm_s16le", str(voice),
            ], check=True, capture_output=True, text=True)
            subprocess.run([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i", "sine=frequency=880:sample_rate=48000:duration=5",
                "-c:a", "pcm_s16le", str(music),
            ], check=True, capture_output=True, text=True)
            graph = build_audio_mix_filter(0, 1, 0.04).replace("[ducked]", "[ducked_src]")
            graph = graph.replace(
                "[voice_mix][ducked_src]amix",
                "[ducked_src]asplit=2[ducked][ducked_mix];[voice_mix][ducked_mix]amix",
            )
            subprocess.run([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-i", str(voice), "-i", str(music),
                "-filter_complex", graph,
                "-map", "[ducked]", "-c:a", "pcm_s16le", str(ducked),
                "-map", "[aout]", "-c:a", "pcm_s16le", str(mixed),
            ], check=True, capture_output=True, text=True)
            quiet_rms = self._rms(ducked, 0.5, 1.5)
            speech_rms = self._rms(ducked, 2.5, 3.5)
            self.assertGreater(quiet_rms, 0.001)
            self.assertLess(speech_rms, quiet_rms * 0.65)
            self.assertTrue(mixed.is_file())
            with wave.open(str(mixed), "rb") as output:
                self.assertEqual(output.getnchannels(), 2)
                self.assertEqual(output.getframerate(), 48000)

    def test_music_gain_is_bounded(self):
        with self.assertRaisesRegex(ValueError, "between 0 and 0.08"):
            build_audio_mix_filter(0, 1, 0.5)


if __name__ == "__main__":
    unittest.main()
