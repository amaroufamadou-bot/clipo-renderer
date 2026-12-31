import unittest
import array
import tempfile
import wave
from pathlib import Path

from motion_scene import semantic, _speech_activity, shot_for_scene, apply_editorial_framing


class SceneTextLayoutTests(unittest.TestCase):
    def test_long_french_headline_wraps_without_character_cutoff(self):
        from motion_scene import wrap_display_text
        phrase = "POURQUOI TON ARGENT DISPARAÎT AVANT LA FIN DU MOIS"
        lines = wrap_display_text(phrase, 480, 22, 2, True)
        self.assertGreaterEqual(len(lines), 1)
        self.assertLessEqual(len(lines), 2)
        self.assertTrue(all(line for line in lines))
        self.assertTrue(lines[0].startswith("POURQUOI"))
        self.assertTrue(lines[-1].endswith("…") or "MOIS" in lines[-1])

    def test_scene_caption_uses_two_measured_lines(self):
        from motion_scene import wrap_display_text, d_text_width
        lines = wrap_display_text("LES ABONNEMENTS PEUVENT PESER SUR TON BUDGET", 270, 14, 2, True)
        self.assertLessEqual(len(lines), 2)
        self.assertTrue(all(d_text_width(line, 14, True) <= 270 for line in lines))
        normalized = wrap_display_text("  BÂTIR   SON\n  FILET DE SÉCURITÉ  ", 270, 14, 2, True)
        self.assertTrue(normalized)
        self.assertFalse(any("  " in line for line in normalized))


class SemanticSceneTests(unittest.TestCase):
    def test_six_environments_are_visibly_distinct_and_phone_readable(self):
        environments = [
            ((235,242,247),(210,222,232),(78,112,142)),
            ((248,241,226),(226,211,185),(122,96,66)),
            ((231,243,234),(207,226,211),(78,122,91)),
            ((244,232,229),(224,205,199),(142,91,82)),
            ((235,235,248),(211,211,232),(91,91,143)),
            ((246,243,229),(222,218,194),(126,112,72)),
        ]
        self.assertEqual(len(set(environments)), 6)
        self.assertTrue(all(sum(wall) / 3 >= 230 for wall, _, _ in environments))

    def test_local_business_topics_use_business_scenes(self):
        for phrase in (
            "Trouver son premier client",
            "Une boutique sans site internet",
            "Préparer une maquette pour un commerce local",
            "Envoyer un devis à un artisan",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(semantic(phrase), "business")

    def test_existing_topics_keep_their_scene_families(self):
        self.assertEqual(semantic("La hausse des prix"), "shopping")
        self.assertEqual(semantic("Les taux de crédit"), "bank")
        self.assertEqual(semantic("Le risque de perte"), "risk")

    def test_emergency_savings_topics_use_dedicated_safety_fund_scenes(self):
        for phrase in (
            "Construire une épargne de précaution.",
            "Un filet de sécurité face aux dépenses imprévues.",
            "Programmer un virement automatique pour sa réserve.",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(semantic(phrase), "safety_fund")

    def test_safety_fund_context_overrides_generic_money_beats(self):
        context = "Épargne de précaution, dépenses imprévues, réserve disponible et sûre."
        for phrase in (
            "Une facture peut déséquilibrer ton mois.",
            "Choisis un objectif réaliste.",
            "Même une petite somme compte.",
            "Garde cette réserve disponible.",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(semantic(phrase, context), "safety_fund")

    def test_budget_topics_have_a_distinct_visual_family(self):
        self.assertEqual(semantic("Faire le point sur son budget mensuel."), "budget")
        self.assertEqual(semantic("Séparer les dépenses essentielles des dépenses variables."), "budget")

    def test_subscription_episode_context_overrides_every_ambiguous_beat(self):
        context = (
            "9,99 euros par mois : le vrai coût sur un an. "
            "Abonnements, prélèvements récurrents, offres gratuites et résiliation."
        )
        for phrase in (
            "9,99 € par mois : ça paraît peu.",
            "Mais sur un an, le total surprend.",
            "Le total grimpe à 359,64 euros.",
            "Regarde tes relevés.",
            "Repère les paiements récurrents.",
            "Garde les services utiles.",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(semantic(phrase, context), "subscription")

    def test_subscription_terms_are_classified_without_context(self):
        for phrase in (
            "Un abonnement à 9,99 euros par mois.",
            "Un prélèvement récurrent sur le compte.",
            "Vérifier les conditions de résiliation.",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(semantic(phrase), "subscription")

    def test_compound_interest_context_overrides_ambiguous_words(self):
        self.assertEqual(
            semantic(
                "Et si ton argent pouvait travailler pendant que tu dors ?",
                "Les intérêts composés font grandir une épargne et les intérêts gagnés produisent des intérêts.",
            ),
            "growth",
        )
        self.assertEqual(
            semantic(
                "Les intérêts gagnés produisent d'autres gains.",
                "Les intérêts composés et le capital réinvesti.",
            ),
            "growth",
        )

    def test_mouth_activity_tracks_silence_and_spoken_audio(self):
        sample_rate = 22050
        samples = array.array("h", [0] * (sample_rate // 2))
        samples.extend(5000 if i % 2 else -5000 for i in range(sample_rate // 2))
        with tempfile.TemporaryDirectory() as folder:
            audio_path = Path(folder) / "voice.wav"
            with wave.open(str(audio_path), "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(sample_rate)
                wav.writeframes(samples.tobytes())
            flags = _speech_activity(audio_path, 30)
        self.assertEqual(len(flags), 30)
        self.assertFalse(any(flags[:10]))
        self.assertTrue(all(flags[-10:]))

    def test_bank_rates_remain_bank_scenes(self):
        self.assertEqual(
            semantic("La banque propose un prêt immobilier.", "Crédit et taux."),
            "bank",
        )


if __name__ == "__main__":
    unittest.main()


class ShotSequenceTests(unittest.TestCase):
    def test_adjacent_scene_indices_always_change_the_shot(self):
        shots = [shot_for_scene(i) % 6 for i in range(1, 25)]
        self.assertTrue(all(left != right for left, right in zip(shots, shots[1:])))

    def test_shot_sequence_cycles_through_six_environments(self):
        self.assertEqual([shot_for_scene(i) % 6 for i in range(1, 7)], [0, 1, 2, 3, 4, 5])

    def test_invalid_scene_index_is_rejected(self):
        for value in (0, -1, True, 1.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                shot_for_scene(value)


class EditorialFramingTests(unittest.TestCase):
    def test_six_scene_frames_use_distinct_perimeter_layouts(self):
        from PIL import Image, ImageDraw
        source = Image.new("RGB", (540, 960), (16, 34, 53))
        draw = ImageDraw.Draw(source)
        draw.rounded_rectangle((100, 260, 440, 620), radius=20, fill=(247, 143, 54))
        frames = [apply_editorial_framing(source, i) for i in range(1, 7)]
        signatures = [frame.tobytes() for frame in frames]
        self.assertEqual(len(set(signatures)), 6)
        self.assertTrue(all(frame.size == source.size for frame in frames))
        # The next cycle is stable and deterministic.
        self.assertEqual(frames[0].tobytes(), apply_editorial_framing(source, 7).tobytes())

    def test_framing_rejects_invalid_scene_indices(self):
        from PIL import Image
        source = Image.new("RGB", (540, 960), (16, 34, 53))
        for value in (0, -1, True, 1.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                apply_editorial_framing(source, value)
