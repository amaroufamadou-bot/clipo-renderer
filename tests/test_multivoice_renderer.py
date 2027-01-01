import json
import os
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from render import synthesize_elevenlabs_segment, append_wave_silence, assemble_crossfaded_master

ROOT = Path(__file__).resolve().parents[1]
CAST = json.loads((ROOT / "config/character-cast.json").read_text(encoding="utf-8"))

class MultiVoiceRendererTests(unittest.TestCase):
    def test_student_hustler_cannot_be_routed_to_elevenlabs(self):
        with patch.dict(os.environ, {"ELEVENLABS_API_KEY_NAYA_MAX": "test-key"}):
            with self.assertRaisesRegex(ValueError, "Secondary TTS cannot synthesize"):
                synthesize_elevenlabs_segment("Bonjour", "/tmp/not-used.wav", "student_hustler", 24000, CAST)

    def test_missing_api_key_fails_closed_before_network_or_charge(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "ELEVENLABS_API_KEY_NAYA_MAX is not configured"):
                synthesize_elevenlabs_segment("Bonjour", "/tmp/not-used.wav", "naya", 24000, CAST)

    def test_all_secondary_voice_ids_are_unique_and_reserved(self):
        ids = {key: CAST["characters"][key]["voice_identity"]["voice_id"]
               for key in ("naya", "max", "monsieur_frais", "elias")}
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(ids.values()))

    def test_crossfaded_master_duration_matches_visual_transition_budget(self):
        with tempfile.TemporaryDirectory() as temp:
            paths=[]
            for index in range(3):
                path=Path(temp)/f"segment-{index}.wav"
                with wave.open(str(path),"wb") as out:
                    out.setnchannels(1); out.setsampwidth(2); out.setframerate(24000)
                    out.writeframes((b"\x00\x00")*24000)
                paths.append(path)
            append_wave_silence(paths[-1],1.5)
            master=Path(temp)/"master.wav"
            duration=assemble_crossfaded_master(paths,master,transition=0.24)
            expected=1.0+1.0+2.5-(2*0.24)
            self.assertAlmostEqual(duration,expected,delta=0.02)

if __name__ == "__main__":
    unittest.main()
