import unittest

from scripts.editorial_gate import evaluate


BASE = {
    "title": "Pourquoi ton épargne ne progresse pas malgré tes efforts",
    "hook": "Tu économises chaque mois, mais ton épargne ne progresse presque pas ?",
    "script": (
        "Imaginons un cas concret : une personne met cinquante euros de côté chaque mois. "
        "Sur une année, cela représente six cents euros avant intérêts. Le résultat dépend "
        "des frais, de la régularité et du support choisi. Attention, un rendement n'est jamais "
        "garanti et chaque placement comporte des risques."
    ),
    "cta": "Abonne-toi à Wealth Factory pour comprendre les mécanismes de l'argent.",
    "format": "long-form",
    "sources": ["https://www.banque-france.fr/", "https://www.service-public.fr/"],
    "sources_verified": True,
    "research_notes": "Les calculs arithmétiques ont été revérifiés et les limites du placement sont expliquées.",
    "originality_angle": "Comparer une épargne mensuelle constante à une situation où les frais réduisent le résultat.",
}


class EditorialGateTests(unittest.TestCase):
    def test_complete_brief_is_not_blocked(self):
        result = evaluate(BASE)
        self.assertNotEqual(result["status"], "blocked")
        self.assertEqual(len(result["sources"]), 2)

    def test_missing_sources_blocks_render(self):
        item = dict(BASE, sources=[])
        result = evaluate(item)
        self.assertEqual(result["status"], "blocked")
        self.assertTrue(any("source" in x.lower() for x in result["blockers"]))

    def test_unverified_sources_block_render(self):
        item = dict(BASE, sources_verified=False)
        self.assertEqual(evaluate(item)["status"], "blocked")

    def test_missing_originality_angle_blocks_render(self):
        item = dict(BASE, originality_angle="")
        self.assertEqual(evaluate(item)["status"], "blocked")

    def test_review_warnings_do_not_claim_youtube_score(self):
        result = evaluate(BASE)
        self.assertIn("YouTube", result["note"])
        self.assertIn("status", result)


if __name__ == "__main__":
    unittest.main()
