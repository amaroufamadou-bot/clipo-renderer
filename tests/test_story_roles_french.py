import unittest

from render import story_role


class FrenchStoryRoleTests(unittest.TestCase):
    def test_example_cues(self):
        for phrase in ("Imagine un budget serré.", "Prenons un exemple concret.", "Par exemple, 20 euros par mois."):
            with self.subTest(phrase=phrase):
                self.assertEqual(story_role(phrase, 1, 5), "EXEMPLE")

    def test_consequence_cues(self):
        for phrase in ("Donc, tu économises davantage.", "En réalité, le coût est plus élevé.", "Cela signifie que tu dois anticiper."):
            with self.subTest(phrase=phrase):
                self.assertEqual(story_role(phrase, 1, 5), "CONSÉQUENCE")

    def test_concept_cues(self):
        for phrase in ("La définition du rendement est simple.", "Ce terme désigne le montant restant.", "On appelle cela une charge fixe."):
            with self.subTest(phrase=phrase):
                self.assertEqual(story_role(phrase, 1, 5), "CONCEPT")

    def test_mechanism_cues(self):
        for phrase in ("Parce que les prix augmentent.", "Ce montant provient de tes charges.", "Cela entraîne des frais supplémentaires."):
            with self.subTest(phrase=phrase):
                self.assertEqual(story_role(phrase, 1, 5), "MÉCANISME")


if __name__ == "__main__":
    unittest.main()
