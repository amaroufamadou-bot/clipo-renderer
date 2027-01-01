import math
import tempfile
import unittest
import wave
from pathlib import Path

from render import split_continuous_voice, assemble_segment_wavs, narration_pace_is_acceptable, narration_pace_with_hold_is_acceptable, count_narration_words, build_narration_chunks, scene_narration_pace_is_acceptable, native_min_tokens_for_pace, native_max_tokens_for_pace, adaptive_native_min_tokens, MAX_NATIVE_TAKES, MAX_MODEL_GENERATIONS_PER_NATIVE_TAKE


class VoicePacingTests(unittest.TestCase):
    def test_narration_word_counter_handles_french_text(self):
        self.assertEqual(
            count_narration_words("L'épargne de précaution protège ton budget en 2027."),
            8,
        )

    def test_long_narration_is_grouped_into_short_complete_phrase_chunks(self):
        phrases = [
            "Première phrase avec cinq mots.",
            "Deuxième phrase avec cinq mots.",
            "Troisième phrase avec cinq mots.",
            "Quatrième phrase avec cinq mots.",
        ]
        chunks = build_narration_chunks(phrases, min_words=8, max_words=12)
        self.assertEqual(len(chunks), 2)
        self.assertEqual(
            sum(count_narration_words(chunk) for chunk in chunks),
            count_narration_words(" ".join(phrases)),
        )
        self.assertTrue(all(count_narration_words(chunk) <= 12 for chunk in chunks))

    def test_narration_word_counter_rejects_empty_or_whitespace_text(self):
        self.assertEqual(count_narration_words(""), 0)
        self.assertEqual(count_narration_words("   \n\t "), 0)

    def test_long_scene_text_is_split_only_at_sentence_boundaries(self):
        text = "Une phrase assez longue pour ouvrir le sujet. Une deuxième phrase qui développe le point."
        chunks = build_narration_chunks([text], min_words=8, max_words=12)
        self.assertEqual(chunks, [
            "Une phrase assez longue pour ouvrir le sujet.",
            "Une deuxième phrase qui développe le point.",
        ])
        self.assertEqual(
            sum(count_narration_words(chunk) for chunk in chunks),
            count_narration_words(text),
        )

    def make_voice(self, path, seconds=10, sample_rate=1000):
        with wave.open(str(path), "wb") as target:
            target.setnchannels(1)
            target.setsampwidth(2)
            target.setframerate(sample_rate)
            target.writeframes(b"\x01\x00" * seconds * sample_rate)

    def test_scene_narration_pace_is_checked_before_visual_rendering(self):
        segments = [("HOOK", "un deux trois quatre cinq six sept huit neuf dix")]
        self.assertTrue(scene_narration_pace_is_acceptable(segments, [3.5])[0])
        self.assertFalse(scene_narration_pace_is_acceptable(segments, [2.0])[0])
        self.assertFalse(scene_narration_pace_is_acceptable(segments, [20.0])[0])
        self.assertFalse(scene_narration_pace_is_acceptable(segments, [])[0])

    def test_silent_end_card_hold_does_not_change_spoken_pace_validation(self):
        self.assertTrue(narration_pace_with_hold_is_acceptable(126, 52.0, 1.5))
        self.assertTrue(narration_pace_with_hold_is_acceptable(126, 52.0, 3.0))
        self.assertFalse(narration_pace_with_hold_is_acceptable(126, 61.0, 1.5))
        self.assertFalse(narration_pace_with_hold_is_acceptable(126, 40.0, 1.5))
        self.assertFalse(narration_pace_with_hold_is_acceptable(0, 48.0, 1.5))

    def test_native_voice_retry_budget_is_capped_without_relaxing_cadence_gate(self):
        self.assertEqual(MAX_NATIVE_TAKES, 4)
        self.assertEqual(MAX_MODEL_GENERATIONS_PER_NATIVE_TAKE, 1)
        self.assertGreater(native_max_tokens_for_pace(172), native_min_tokens_for_pace(172))
        self.assertTrue(narration_pace_is_acceptable(125))
        self.assertFalse(narration_pace_is_acceptable(150))
        self.assertFalse(narration_pace_is_acceptable(124.9))
        self.assertFalse(narration_pace_is_acceptable(150.1))

    def test_native_token_floor_targets_the_reference_cadence_without_audio_time_stretch(self):
        self.assertEqual(native_min_tokens_for_pace(172), 406)
        self.assertEqual(native_min_tokens_for_pace(107), 253)
        with self.assertRaises(ValueError):
            native_min_tokens_for_pace(0)

    def test_adaptive_native_token_floor_corrects_only_the_measured_miss(self):
        base = native_min_tokens_for_pace(172)
        self.assertEqual(adaptive_native_min_tokens(base, 130), base)
        self.assertGreater(adaptive_native_min_tokens(base, 200), base)
        self.assertLess(adaptive_native_min_tokens(base, 120), base)
        self.assertEqual(adaptive_native_min_tokens(base, 158), math.ceil(base * math.sqrt(158 / 130)))
        self.assertEqual(adaptive_native_min_tokens(base, 126.9), math.ceil(base * math.sqrt(126.9 / 130)))
        with self.assertRaises(ValueError):
            adaptive_native_min_tokens(base, float("nan"))

    def test_native_narration_pace_gate_rejects_rushed_or_invalid_candidates(self):
        self.assertFalse(narration_pace_is_acceptable(145))
        self.assertTrue(narration_pace_is_acceptable(135))
        self.assertTrue(narration_pace_is_acceptable(125))
        self.assertFalse(narration_pace_is_acceptable(150))
        self.assertFalse(narration_pace_is_acceptable(150.1))
        self.assertFalse(narration_pace_is_acceptable(175))
        self.assertFalse(narration_pace_is_acceptable(186))
        self.assertFalse(narration_pace_is_acceptable(212.8))
        self.assertFalse(narration_pace_is_acceptable(124.9))
        self.assertFalse(narration_pace_is_acceptable(float("nan")))

    def test_section_pauses_and_final_cta_hold_extend_the_single_master_waveform(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "voice.wav"
            self.make_voice(source)
            segments = [("HOOK", "one two"), ("EXPLICATION", "three four"), ("CTA", "five six")]

            paths, durations = split_continuous_voice(
                source, segments, root, transition=0.24, final_hold_seconds=1.3
            )

            with wave.open(str(source), "rb") as result:
                effective_duration = result.getnframes() / result.getframerate()
                frames = result.readframes(result.getnframes())

            self.assertEqual(len(paths), 3)
            self.assertAlmostEqual(effective_duration, 14.3, places=2)
            self.assertAlmostEqual(sum(durations) - 2 * 0.24, effective_duration, places=2)
            self.assertNotEqual(frames[3333 * 2:(3333 + 1300) * 2], b"\x00" * 1300 * 2)
            final_pause_start = 13000
            self.assertEqual(
                frames[final_pause_start * 2:(final_pause_start + 1300) * 2],
                b"\x00" * 1300 * 2,
            )

    def test_sentence_wav_assembly_preserves_measured_boundaries_and_final_hold(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            paths = []
            for index, seconds in enumerate((1, 2, 3), 1):
                path = root / f"sentence-{index}.wav"
                self.make_voice(path, seconds=seconds)
                paths.append(path)
            target = root / "master.wav"
            duration = assemble_segment_wavs(paths, target, final_hold_seconds=1.5)
            self.assertAlmostEqual(duration, 7.5, places=2)
            with wave.open(str(paths[-1]), "rb") as final_scene:
                self.assertAlmostEqual(final_scene.getnframes() / final_scene.getframerate(), 4.5, places=2)
            with wave.open(str(target), "rb") as master:
                self.assertEqual(master.getframerate(), 1000)
                self.assertEqual(master.getnframes(), 7500)
                frames = master.readframes(master.getnframes())
            self.assertEqual(frames[-3000:], b"\x00" * 3000)

    def test_invalid_final_cta_hold_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "voice.wav"
            self.make_voice(source)
            with self.assertRaises(ValueError):
                split_continuous_voice(
                    source, [("HOOK", "one two"), ("CTA", "three four")],
                    root, final_hold_seconds=3.1
                )


if __name__ == "__main__":
    unittest.main()
