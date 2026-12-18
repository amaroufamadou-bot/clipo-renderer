import json
import tempfile
import unittest
from pathlib import Path

from wealth_factory.editorial import compile_episode, validate_brief


def sample_brief():
    return {
        "episode_id": "skill-building-basics",
        "title": "Build One Valuable Skill",
        "pillar": "income-skills",
        "audience": "Beginners exploring practical skills",
        "angle": "Show a realistic learning path instead of promising quick money.",
        "hook": "Want to build a skill people actually need?",
        "cta": "Choose one skill, make a small project, and improve it.",
        "style": "explainer-2d",
        "sources": [{
            "id": "s1", "title": "Small business resources", "publisher": "Official agency",
            "url": "https://example.gov/business", "source_type": "official",
            "primary": True, "accessed_at": "2026-12-18"
        }],
        "claims": [{
            "id": "c1", "text": "Businesses may need help with basic digital tasks.",
            "type": "general", "source_ids": ["s1"]
        }],
        "beats": [{
            "narration": "Small businesses often need clear websites, useful videos, and simpler ways to manage repetitive work. Start by choosing one problem you can solve. Learn the basics, make a sample project, and ask for feedback before offering a service.",
            "claim_ids": ["c1"]
        }],
        "fact_check": {"status": "pending"}
    }


class EditorialPipelineTests(unittest.TestCase):
    def test_valid_brief_passes_with_fact_check_warning(self):
        errors, warnings = validate_brief(sample_brief())
        self.assertEqual(errors, [])
        self.assertTrue(any("fact-check is pending" in item for item in warnings))

    def test_platform_policy_claim_requires_official_source(self):
        brief = sample_brief()
        brief["claims"][0]["type"] = "platform-policy"
        brief["sources"][0]["source_type"] = "reputable-secondary"
        brief["sources"][0]["primary"] = False
        errors, _ = validate_brief(brief)
        self.assertTrue(any("official platform source" in item for item in errors))

    def test_claim_requires_existing_source(self):
        brief = sample_brief()
        brief["claims"][0]["source_ids"] = ["missing"]
        errors, _ = validate_brief(brief)
        self.assertTrue(any("unknown source id" in item for item in errors))

    def test_rejects_non_https_source(self):
        brief = sample_brief()
        brief["sources"][0]["url"] = "http://example.gov/business"
        errors, _ = validate_brief(brief)
        self.assertTrue(any("HTTPS" in item for item in errors))

    def test_compiles_renderer_input_and_dossier(self):
        brief = sample_brief()
        with tempfile.TemporaryDirectory() as temp:
            path, warnings = compile_episode(brief, Path(temp))
            payload = json.loads((path / "render-input.json").read_text())
            self.assertEqual(payload["title"], brief["title"])
            self.assertTrue((path / "narration-en.txt").is_file())
            self.assertTrue((path / "research-dossier.md").is_file())
            self.assertTrue(any("fact-check is pending" in item for item in warnings))

    def test_rejects_unsafe_episode_id(self):
        brief = sample_brief()
        brief["episode_id"] = "../outside"
        errors, _ = validate_brief(brief)
        self.assertTrue(any("episode_id" in item for item in errors))

    def test_rejects_impossible_source_date(self):
        brief = sample_brief()
        brief["sources"][0]["accessed_at"] = "2026-02-31"
        errors, _ = validate_brief(brief)
        self.assertTrue(any("real YYYY-MM-DD date" in item for item in errors))

    def test_rejects_unknown_pillar(self):
        brief = sample_brief()
        brief["pillar"] = "get-rich-quick"
        errors, _ = validate_brief(brief)
        self.assertTrue(any("Unsupported editorial pillar" in item for item in errors))

    def test_malformed_source_id_does_not_crash_validator(self):
        brief = sample_brief()
        brief["claims"][0]["source_ids"] = [["nested"]]
        errors, _ = validate_brief(brief)
        self.assertTrue(any("unknown source id" in item for item in errors))

    def test_malformed_claim_type_does_not_crash_validator(self):
        brief = sample_brief()
        brief["claims"][0]["type"] = ["financial"]
        errors, _ = validate_brief(brief)
        self.assertTrue(any("unsupported claim type" in item for item in errors))

    def test_malformed_source_type_does_not_crash_validator(self):
        brief = sample_brief()
        brief["sources"][0]["source_type"] = ["official"]
        brief["claims"][0]["type"] = "financial"
        errors, _ = validate_brief(brief)
        self.assertTrue(any("source_type must be text" in item for item in errors))


if __name__ == "__main__":
    unittest.main()
