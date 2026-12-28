import unittest
from pathlib import Path
import tempfile
from scripts.render_long_form import validate_item, make_scenes, make_srt, performance_for, mascot_asset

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
    def test_voice_performance_changes_with_rhetorical_beat(self):
        question = performance_for("Pourquoi ton budget disparaît-il ?")
        punch = performance_for("Mais attention, le résultat est immédiat !")
        explanation = performance_for("Une méthode simple permet de mieux anticiper les dépenses.")
        self.assertNotEqual(question, punch)
        self.assertNotEqual(punch, explanation)
        self.assertNotEqual(question, explanation)

    def test_mascot_pose_uses_official_asset_or_hd_fallback(self):
        for pose in ("standing", "pointing", "presenting"):
            asset = mascot_asset(pose)
            self.assertTrue(asset is None or asset.name in (
                f"student-hustler-{pose}.webp", f"student-hustler-{pose}-hd.webp"
            ))

    def test_srt_is_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "captions.srt"
            make_srt("Un deux trois quatre cinq six sept huit neuf dix", 12.0, target)
            self.assertIn("-->", target.read_text(encoding="utf-8"))

if __name__ == "__main__": unittest.main()
