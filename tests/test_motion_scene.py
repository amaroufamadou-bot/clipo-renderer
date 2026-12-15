import unittest

from motion_scene import semantic


class SemanticSceneTests(unittest.TestCase):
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

    def test_bank_rates_remain_bank_scenes(self):
        self.assertEqual(
            semantic("La banque propose un prêt immobilier.", "Crédit et taux."),
            "bank",
        )


if __name__ == "__main__":
    unittest.main()
