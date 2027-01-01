import json
import os
import tempfile
import unittest
import wave
from unittest.mock import patch
from pathlib import Path

from render import split_continuous_voice, assemble_segment_wavs, narration_pace_is_acceptable, narration_pace_with_hold_is_acceptable, count_narration_words, build_narration_chunks, scene_narration_pace_is_acceptable, voice_direction_prompt, voice_direction_controls, voice_min_tokens, voice_min_tokens_for_attempt, load_clipo_scene_plan, resolve_music_gain, parse_clipo_subtitle_override, build_scene_transition, resolve_scene_durations


class VoicePacingTests(unittest.TestCase):
    def test_timeline_transition_choices_are_rendered_distinctly(self):
        cut = build_scene_transition("v0", "1:v", "cut", 2.0)
        fade = build_scene_transition("v0", "1:v", "fade", 2.0)
        dissolve = build_scene_transition("v0", "1:v", "dissolve", 2.0)
        slide = build_scene_transition("v0", "1:v", "slide", 2.0)
        self.assertIn("duration=0.033333", cut)
        self.assertIn("transition=fade", fade)
        self.assertIn("transition=dissolve", dissolve)
        self.assertIn("transition=slideleft", slide)
        self.assertNotEqual(cut, fade)
        self.assertNotEqual(fade, dissolve)
        with self.assertRaises(ValueError):
            build_scene_transition("v0", "1:v", "flash", 2.0)


    def test_requested_timeline_durations_are_applied_to_visual_scenes(self):
        actual = resolve_scene_durations(
            [5.0, 10.0, 8.0, 1.5],
            [{"requestedDuration": 6.0}, {"requestedDuration": 4.0}],
        )
        self.assertEqual(actual[1:3], [6.0, 4.0])
        self.assertAlmostEqual(sum(actual), 24.5)
        self.assertEqual(actual[-1], 1.5)

    def test_timeline_rejects_scene_durations_that_exceed_available_runtime(self):
        with self.assertRaises(ValueError):
            resolve_scene_durations(
                [5.0, 10.0, 8.0, 1.5],
                [{"requestedDuration": 18.0}, {"requestedDuration": 8.0}],
            )

    def test_timeline_keeps_cta_hold_when_only_one_scene_duration_is_overridden(self):
        actual = resolve_scene_durations(
            [4.0, 12.0, 9.0, 2.0],
            [{"requestedDuration": 7.0}, {}],
        )
        self.assertEqual(actual[1], 7.0)
        self.assertEqual(actual[-1], 1.5)
        self.assertAlmostEqual(sum(actual), 27.0)
        self.assertGreaterEqual(actual[0], 0.0)
        self.assertGreaterEqual(actual[2], 0.0)

    def test_clipo_scene_plan_preserves_visual_intent_duration_and_transition(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scenes.json"
            path.write_text(json.dumps([{
                "text": "Une scène de démonstration.",
                "visualPrompt": "Plan rapproché, carnet ouvert.",
                "duration": 8,
                "transition": "slide",
            }]), encoding="utf-8")
            with patch.dict(os.environ, {"CLIPO_SCENE_PLAN_PATH": str(path)}):
                plan = load_clipo_scene_plan()
        self.assertEqual(plan[0]["text"], "Une scène de démonstration.")
        self.assertEqual(plan[0]["visualPrompt"], "Plan rapproché, carnet ouvert.")
        self.assertEqual(plan[0]["requestedDuration"], 8.0)
        self.assertEqual(plan[0]["transition"], "slide")

    def test_clipo_scene_plan_rejects_unsupported_transition(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scenes.json"
            path.write_text(json.dumps([{"text": "Scène", "transition": "flash"}]), encoding="utf-8")
            with patch.dict(os.environ, {"CLIPO_SCENE_PLAN_PATH": str(path)}):
                with self.assertRaises(ValueError):
                    load_clipo_scene_plan()

    def test_music_gain_is_bounded_and_configurable(self):
        with patch.dict(os.environ, {"CLIPO_MUSIC_GAIN": "0.024"}):
            self.assertEqual(resolve_music_gain(), 0.024)
        with patch.dict(os.environ, {"CLIPO_MUSIC_GAIN": "0.5"}):
            with self.assertRaises(ValueError):
                resolve_music_gain()

    def test_clipo_subtitle_override_is_validated_against_voice_duration(self):
        srt = "1\n00:00:00,000 --> 00:00:01,000\nBonjour Clipo\n"
        cues = parse_clipo_subtitle_override(srt, 5)
        self.assertEqual(cues[2], "Bonjour Clipo")
        with self.assertRaises(ValueError):
            parse_clipo_subtitle_override("1\n00:00:04,000 --> 00:00:06,000\nTrop long\n", 5)

    def test_supported_french_voice_directions_resolve_to_distinct_prompts(self):
        directions = ("documentary", "pedagogical", "dynamic", "neutral")
        prompts = [voice_direction_prompt(direction) for direction in directions]
        self.assertEqual(len(set(prompts)), len(directions))
        self.assertTrue(all("exactement le même timbre" in p.lower() for p in prompts))

    def test_render_workflow_installs_the_french_voxcpm2_runtime(self):
        workflow = (Path(__file__).resolve().parents[1] / ".github" / "workflows" / "render-video.yml").read_text(encoding="utf-8")
        self.assertIn("pip install voxcpm soundfile", workflow)
        self.assertIn("from voxcpm import VoxCPM", workflow)
        self.assertNotIn("en_US-lessac-medium.onnx", workflow)
        self.assertIn("Clipo Studio — QA candidate", workflow)

    def test_manual_render_workflow_exposes_bounded_music_gain(self):
        workflow = (Path(__file__).resolve().parents[1] / ".github" / "workflows" / "render-video.yml").read_text(encoding="utf-8")
        self.assertIn("CLIPO_MUSIC_GAIN: ${{ inputs.music_gain }}", workflow)
        for gain in ('"0.000"', '"0.018"', '"0.080"'):
            self.assertIn("- " + gain, workflow)
        self.assertIn('default: "0.018"', workflow)
        self.assertIn('between 0 and 0.08', (Path(__file__).resolve().parents[1] / "render.py").read_text(encoding="utf-8"))

    def test_voice_synthesis_retries_with_six_distinct_natural_cadence_directions(self):
        controls = voice_direction_controls("documentary")
        self.assertEqual(len(controls), 6)
        self.assertEqual(len(set(controls)), 6)
        self.assertTrue(all("même timbre" in prompt.lower() for prompt in controls))
        self.assertTrue(all("cadence" in prompt.lower() for prompt in controls))
        self.assertTrue(all("135 à 145 mots par minute" in prompt.lower() or "135–145 mots par minute" in prompt.lower() or "140 mots par minute" in prompt.lower() for prompt in controls))
        self.assertTrue(all("ralentir légèrement" not in prompt.lower() and "parler lentement" not in prompt.lower() for prompt in controls))

    def test_voice_min_token_budget_targets_measured_native_pace(self):
        self.assertEqual(voice_min_tokens(14), 19)
        self.assertGreater(voice_min_tokens(30), voice_min_tokens(14))
        with self.assertRaises(ValueError):
            voice_min_tokens(0)
        source = (Path(__file__).resolve().parents[1] / "render.py").read_text(encoding="utf-8")
        self.assertIn("min_len=voice_min_tokens_for_attempt(words,attempt)", source)

    def test_voxcpm_attempts_use_adaptive_native_token_budgets(self):
        self.assertEqual([voice_min_tokens_for_attempt(45, i) for i in range(1, 7)],
                         [90, 95, 100, 104, 108, 113])
        self.assertGreater(voice_min_tokens_for_attempt(100, 1), voice_min_tokens_for_attempt(45, 1))
        with self.assertRaises(ValueError):
            voice_min_tokens_for_attempt(45, 0)
        with self.assertRaises(ValueError):
            voice_min_tokens_for_attempt(0, 1)

    def test_short_and_longform_renderers_use_shorter_native_tts_chunks(self):
        root = Path(__file__).resolve().parents[1]
        render_source = (root / "render.py").read_text(encoding="utf-8")
        longform_source = (root / "scripts" / "clipo_longform.py").read_text(encoding="utf-8")
        self.assertIn("min_words=10,max_words=20", render_source)
        self.assertIn("def narration_chunks(chapter_text: str, min_words: int = 10, max_words: int = 20)", longform_source)

    def test_synthesis_stops_after_first_compliant_native_take(self):
        import ast

        renderer = Path(__file__).resolve().parents[1] / "render.py"
        source = renderer.read_text(encoding="utf-8")
        tree = ast.parse(source)
        synthesize = next(
            node for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == "synthesize"
        )
        compliant_branches = [
            node for node in ast.walk(synthesize)
            if isinstance(node, ast.If)
            and isinstance(node.test, ast.Call)
            and isinstance(node.test.func, ast.Name)
            and node.test.func.id == "narration_pace_is_acceptable"
        ]
        self.assertTrue(compliant_branches, "Synthesis must validate the native take's measured cadence.")
        self.assertTrue(
            any(any(isinstance(child, ast.Break) for child in ast.walk(branch))
                for branch in compliant_branches),
            "Synthesis must stop after the first compliant native take.",
        )
        self.assertIn("best_candidate=candidate; best_rate=wpm", source)
        self.assertNotIn("132<=wpm<=142", source)

    def test_unknown_voice_direction_fails_closed(self):
        with self.assertRaises(ValueError):
            voice_direction_prompt("celebrity-clone")

    def test_manual_render_workflow_exposes_only_supported_voice_directions(self):
        workflow = (Path(__file__).resolve().parents[1] / ".github" / "workflows" / "render-video.yml").read_text(encoding="utf-8")
        for direction in ("documentary", "pedagogical", "dynamic", "neutral"):
            self.assertIn("- " + direction, workflow)
        self.assertIn("CLIPO_VOICE_DIRECTION: ${{ inputs.voice_direction }}", workflow)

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

    def test_short_final_cta_is_merged_into_previous_native_tts_chunk(self):
        first = " ".join(["budget"] * 40) + "."
        final = " ".join(["merci"] * 6) + "."
        chunks = build_narration_chunks([first, final], min_words=20, max_words=45)
        self.assertEqual(len(chunks), 1)
        self.assertEqual(count_narration_words(chunks[0]), 46)
        self.assertTrue(chunks[0].endswith(final))

    def test_narration_word_counter_rejects_empty_or_whitespace_text(self):
        self.assertEqual(count_narration_words(""), 0)
        self.assertEqual(count_narration_words("   \n\t "), 0)

    def test_long_scene_text_is_split_only_at_sentence_boundaries(self):
        text = "Une phrase assez longue pour ouvrir le sujet. Une deuxième phrase qui développe le point."
        chunks = build_narration_chunks([text], min_words=8, max_words=12)
        self.assertEqual(chunks, [
            "Une phrase assez longue pour ouvrir le sujet. Une deuxième phrase qui développe le point.",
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

    def test_native_narration_pace_gate_rejects_rushed_or_invalid_candidates(self):
        self.assertTrue(narration_pace_is_acceptable(145))
        self.assertTrue(narration_pace_is_acceptable(135))
        self.assertTrue(narration_pace_is_acceptable(150))
        # Individual native chunks allow a small cadence variance; the final assembled narration remains strictly capped at 150 WPM.
        self.assertTrue(narration_pace_is_acceptable(153.4, max_wpm=155))
        self.assertFalse(narration_pace_is_acceptable(155.1, max_wpm=155))
        self.assertFalse(narration_pace_is_acceptable(212.8))
        self.assertFalse(narration_pace_is_acceptable(150.1))
        self.assertFalse(narration_pace_is_acceptable(124.9))
        self.assertFalse(narration_pace_is_acceptable(float("nan")))

    def test_only_final_cta_hold_extends_the_single_master_waveform(self):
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
            self.assertAlmostEqual(effective_duration, 11.3, places=2)
            self.assertAlmostEqual(sum(durations) - 2 * 0.24, effective_duration, places=2)
            self.assertNotEqual(frames[3333 * 2:(3333 + 1300) * 2], b"\x00" * 1300 * 2)
            final_pause_start = 10000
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
