import unittest
from pathlib import Path
import tempfile
import wave
from scripts.render_long_form import validate_item, make_scenes, performance_for, mascot_asset, split_performance_beats, split_chapters, should_add_transition_sfx, make_timed_srt, fitted_lines, wrap_text, concatenate_pcm_wavs, validate_srt_file

class LongFormTests(unittest.TestCase):
    def setUp(self):
        self.item = {"title": "Comprendre son budget", "hook": "Vous pouvez gagner correctement votre vie et pourtant manquer de visibilité sur vos finances.",
          "script": " ".join(["Un budget permet de comprendre les entrées et les sorties d'argent."] * 100),
          "cta": "Abonnez-vous pour retrouver les prochaines explications financières."}
    def test_accepts_long_form_script(self):
        self.assertGreater(validate_item(self.item), 680)
    def test_rejects_short_script(self):
        with self.assertRaises(ValueError): validate_item(dict(self.item, script="Trop court."))
    def test_scenes_are_split_into_readable_beats(self):
        scenes = make_scenes(self.item)
        self.assertGreater(len(scenes), 1)
        self.assertTrue(all(len(s.split()) <= 80 for s in scenes))
    def test_script_is_divided_into_exactly_three_editorial_acts(self):
        chapters = split_chapters(self.item["script"], [
            "LE CONSTAT", "LE DÉCRYPTAGE", "LE PLAN"
        ])
        self.assertEqual(len(chapters), 3)
        self.assertEqual([chapter["title"] for chapter in chapters],
                         ["LE CONSTAT", "LE DÉCRYPTAGE", "LE PLAN"])

    def test_voice_performance_changes_with_rhetorical_beat(self):
        question = performance_for("Pourquoi ton budget disparaît-il ?")
        punch = performance_for("Mais attention, le résultat est immédiat !")
        explanation = performance_for("Une méthode simple permet de mieux anticiper les dépenses.")
        self.assertNotEqual(question, punch)
        self.assertNotEqual(punch, explanation)
        self.assertNotEqual(question, explanation)
        self.assertLessEqual(int(question[0].replace("%", "")), 0)
        self.assertLessEqual(int(punch[0].replace("%", "")), 0)
        self.assertLessEqual(int(explanation[0].replace("%", "")), 0)

    def test_long_sentences_split_into_editable_beats(self):
        text = ("On entend souvent qu'il faut gagner davantage pour être à l'aise financièrement, "
                "mais ce n'est pas toute l'histoire, et pourtant beaucoup de personnes oublient "
                "de regarder leurs dépenses réelles avant de prendre une décision.")
        beats = split_performance_beats(text)
        self.assertGreater(len(beats), 1)
        self.assertTrue(all(len(beat.split()) <= 22 for beat in beats))

    def test_mascot_pose_uses_official_asset_or_hd_fallback(self):
        for pose in ("standing", "pointing", "presenting"):
            asset = mascot_asset(pose)
            self.assertTrue(asset is None or asset.name in (
                f"student-hustler-{pose}.webp", f"student-hustler-{pose}-hd.webp"
            ))

    def test_sound_effects_are_reserved_for_chapter_cards(self):
        self.assertTrue(should_add_transition_sfx("card"))
        self.assertFalse(should_add_transition_sfx("speech"))
        self.assertFalse(should_add_transition_sfx("scene"))

    def test_subtitles_skip_chapter_cards_and_keep_timeline_offset(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "captions.srt"
            make_timed_srt([
                ("Première phrase de narration.", 2.0),
                ("", 3.2),
                ("Deuxième phrase après le carton.", 2.0),
            ], target)
            content = target.read_text(encoding="utf-8")
            self.assertIn("00:00:05,200 -->", content)
            self.assertNotIn("00:00:02,000 --> 00:00:05,200", content)

    def test_performance_beats_preserve_all_words_and_limit_scene_length(self):
        text = ("Chaque décision financière doit être prise après avoir comparé les coûts, "
                "les risques, les revenus et les conséquences à long terme.")
        beats = split_performance_beats(text)
        self.assertTrue(all(len(beat.split()) <= 10 for beat in beats))
        self.assertEqual([w.lower() for beat in beats for w in beat.split()],
                         [w.lower() for w in text.split()])

    def test_long_form_renderer_uses_animated_scene_engine(self):
        import inspect
        import scripts.render_long_form as renderer
        source = inspect.getsource(renderer.render)
        self.assertIn("motion_scene.render_motion_scene", source)
        self.assertIn("motion_landscape_clip", source)

    def test_text_fitting_never_silently_truncates(self):
        from PIL import Image, ImageDraw
        draw = ImageDraw.Draw(Image.new("RGB", (800, 500)))
        text = " ".join(["motimportant"] * 30)
        font_obj, lines, _ = fitted_lines(draw, text, 700, 450)
        self.assertEqual(" ".join(lines).split(), text.split())
        with self.assertRaises(ValueError):
            fitted_lines(draw, text, 90, 40, start=30, minimum=24)

    def test_pcm_concatenation_keeps_every_frame_without_codec_padding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = []
            for index, frame_count in enumerate((120, 240)):
                path = root / f"part-{index}.wav"
                with wave.open(str(path), "wb") as audio:
                    audio.setnchannels(2)
                    audio.setsampwidth(2)
                    audio.setframerate(48000)
                    audio.writeframes(b"\x00\x00\x00\x00" * frame_count)
                paths.append(path)
            output = root / "timeline.wav"
            concatenate_pcm_wavs(paths, output)
            with wave.open(str(output), "rb") as audio:
                self.assertEqual(audio.getframerate(), 48000)
                self.assertEqual(audio.getnchannels(), 2)
                self.assertEqual(audio.getnframes(), 360)

    def test_srt_validator_accepts_ordered_cues_and_rejects_out_of_range(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "captions.srt"
            target.write_text(
                "1\n00:00:00,000 --> 00:00:01,000\nPremier sous-titre.\n\n"
                "2\n00:00:02,000 --> 00:00:03,000\nDeuxième sous-titre.\n",
                encoding="utf-8")
            self.assertEqual(validate_srt_file(target, 3.1), 2)
            with self.assertRaises(ValueError):
                validate_srt_file(target, 2.5)


if __name__ == "__main__": unittest.main()
