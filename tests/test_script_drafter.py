import unittest
import tempfile
from pathlib import Path

from wealth_factory.script_drafter import build_source_grounded_draft
from wealth_factory.editorial_quality import validate_editorial_quality
from wealth_factory.editorial import validate_brief, compile_episode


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
        self.assertEqual(draft["drafting_mode"], "deterministic-source-grounded")
        self.assertEqual(validate_editorial_quality(draft), [])
        self.assertEqual(validate_brief(draft)[0], [])
        self.assertTrue(all(b["visual_direction"] for b in draft["beats"]))
        self.assertTrue(all(b["estimated_duration_seconds"] >= 2.5 for b in draft["beats"]))
        pacing = draft["editorial_plan"]["narration_pacing"]
        self.assertEqual(pacing["target_words_per_minute"], 125)
        self.assertEqual(pacing["estimated_word_count"], sum(b["word_count"] for b in draft["beats"]))
        self.assertTrue(draft["editorial_plan"]["voice_and_audio"]["human_review_required"])

    def test_supports_multiple_editorial_formats(self):
        for fmt in ("CASE_STUDY", "COMPARISON", "MYTH_VS_REALITY", "DEEP_DIVE", "DOCUMENTARY", "EXPERIMENT"):
            draft = build_source_grounded_draft(**inputs(), format=fmt)
            self.assertEqual(draft["editorial_plan"]["format"], fmt)
            self.assertEqual(validate_editorial_quality(draft), [])
            self.assertEqual(validate_brief(draft)[0], [])

    def test_compiles_editorial_plan_and_scene_visual_directions(self):
        draft = build_source_grounded_draft(**inputs(), format="DOCUMENTARY")
        with tempfile.TemporaryDirectory() as temp:
            path, _ = compile_episode(draft, Path(temp))
            plan = (path / "editorial-plan.md").read_text(encoding="utf-8")
            visuals = (path / "visual-directions.md").read_text(encoding="utf-8")
            self.assertIn("DOCUMENTARY", plan)
            self.assertIn("Domain: Finance and economics", plan)
            self.assertIn("Preferred sources:", plan)
            self.assertIn("Human review required: YES", plan)
            self.assertIn("Target pace: 125 words/minute", plan)
            self.assertIn("Claim IDs: c1", visuals)
            self.assertIn("Estimated duration:", visuals)
            self.assertIn("data chart", visuals)

    def test_rejects_unknown_editorial_format(self):
        with self.assertRaisesRegex(ValueError, "Unsupported editorial format"):
            build_source_grounded_draft(**inputs(), format="UNSUPPORTED")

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



    def test_legacy_brief_without_domain_profile_uses_finance_default(self):
        draft = build_source_grounded_draft(**inputs())
        draft.pop("domain")
        draft["editorial_plan"].pop("domain_profile")
        self.assertEqual(validate_editorial_quality(draft), [])
        with tempfile.TemporaryDirectory() as temp:
            path, _ = compile_episode(draft, Path(temp))
            plan = (path / "editorial-plan.md").read_text(encoding="utf-8")
            self.assertIn("Domain: Finance and economics", plan)

    def test_supports_twelve_domain_profiles(self):
        domains = ("finance", "business", "technology", "history", "sports", "education",
                   "science", "health", "law", "gaming", "culture", "travel")
        for domain in domains:
            with self.subTest(domain=domain):
                draft = build_source_grounded_draft(**inputs(), domain=domain)
                profile = draft["editorial_plan"]["domain_profile"]
                self.assertEqual(profile["domain"], domain)
                self.assertTrue(profile["source_priority"])
                self.assertTrue(profile["visual_vocabulary"])
                self.assertTrue(profile["human_review_required"])
                self.assertEqual(validate_editorial_quality(draft), [])
                self.assertEqual(validate_brief(draft)[0], [])

    def test_health_medical_claim_requires_primary_or_official_source(self):
        data = inputs()
        data["sources"][0]["source_type"] = "secondary"
        data["claims"][0]["type"] = "medical"
        with self.assertRaisesRegex(ValueError, "requires a primary or official source"):
            build_source_grounded_draft(**data, domain="health")

    def test_unknown_domain_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unsupported domain"):
            build_source_grounded_draft(**inputs(), domain="astrology")


if __name__ == "__main__":
    unittest.main()
