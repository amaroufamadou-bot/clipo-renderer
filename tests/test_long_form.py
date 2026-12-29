import unittest
from pathlib import Path
import tempfile
from scripts.render_long_form import validate_item, make_scenes, make_srt, performance_for, mascot_asset, split_performance_beats, split_chapters, should_add_transition_sfx, make_timed_srt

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

    def test_srt_is_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "captions.srt"
            make_srt("Un deux trois quatre cinq six sept huit neuf dix", 12.0, target)
            self.assertIn("-->", target.read_text(encoding="utf-8"))

if __name__ == "__main__": unittest.main()
