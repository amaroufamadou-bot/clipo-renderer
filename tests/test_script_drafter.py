import unittest

from wealth_factory.script_drafter import build_source_grounded_draft


def inputs():
    return {
        "title": "Comprendre les ETF",
        "pillar": "financial-literacy",
        "audience": "Débutants qui veulent comprendre les placements",
        "angle": "Expliquer le fonctionnement sans promettre de rendement.",
        "cta": "Renseignez-vous et vérifiez les risques avant toute décision.",
        "sources": [{
            "id": "s1", "title": "Guide officiel", "publisher": "Autorité publique",
            "url": "https://example.gov/guide", "source_type": "official",
            "accessed_at": "2026-12-30"
        }],
        "claims": [
            {"id": "c1", "text": "Un ETF est un fonds coté en bourse.", "source_ids": ["s1"]},
            {"id": "c2", "text": "Sa valeur peut varier à la hausse comme à la baisse.", "source_ids": ["s1"]},
        ],
    }


class SourceGroundedDraftTests(unittest.TestCase):
    def test_builds_three_hooks_and_source_linked_beats(self):
        draft = build_source_grounded_draft(**inputs())
        self.assertEqual(len(draft["hook_options"]), 3)
        self.assertEqual([b["claim_ids"] for b in draft["beats"]], [["c1"], ["c2"]])
        self.assertEqual([b["narration"] for b in draft["beats"]],
                         [c["text"] for c in inputs()["claims"]])
        self.assertEqual(draft["fact_check"]["status"], "pending")
        self.assertEqual(draft["drafting_mode"], "deterministic-source-grounded-retention-first")

    def test_retention_plan_sets_fast_hook_payoff_and_visual_change_targets(self):
        plan = build_source_grounded_draft(**inputs())["retention_plan"]
        self.assertEqual(plan["opening_hook_target_seconds"], 2)
        self.assertEqual(plan["first_concrete_payoff_target_seconds"], 8)
        self.assertLessEqual(plan["visual_change_target_seconds"], 3)
        self.assertTrue(plan["human_edit_check_required"])
        self.assertIn("CONCRETE_EXAMPLE", plan["devices"])

    def test_rejects_claim_without_source(self):
        data = inputs()
        data["claims"][0]["source_ids"] = []
        with self.assertRaisesRegex(ValueError, "must link"):
            build_source_grounded_draft(**data)

    def test_rejects_unknown_source(self):
        data = inputs()
        data["claims"][0]["source_ids"] = ["missing"]
        with self.assertRaisesRegex(ValueError, "unknown source"):
            build_source_grounded_draft(**data)

    def test_rejects_empty_research(self):
        data = inputs()
        data["sources"] = []
        with self.assertRaisesRegex(ValueError, "source is required"):
            build_source_grounded_draft(**data)

    def test_does_not_claim_to_fact_check(self):
        draft = build_source_grounded_draft(**inputs())
        self.assertIn("Human fact-check", draft["drafting_notice"])
        self.assertEqual(draft["fact_check"]["status"], "pending")
        self.assertIn("not measured outcomes", draft["drafting_notice"])


if __name__ == "__main__":
    unittest.main()
