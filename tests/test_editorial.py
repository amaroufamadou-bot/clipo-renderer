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

    def test_brief_without_sources_or_claims_is_blocked(self):
        brief = sample_brief()
        brief["sources"] = []
        brief["claims"] = []
        brief["beats"][0]["claim_ids"] = []
        errors, _ = validate_brief(brief)
        self.assertTrue(any("At least one source is required" in item for item in errors))
        self.assertTrue(any("At least one explicit" in item for item in errors))

    def test_every_narration_beat_requires_linked_claims(self):
        brief = sample_brief()
        brief["beats"][0]["claim_ids"] = []
        errors, _ = validate_brief(brief)
        self.assertTrue(any("at least one source-linked claim_id" in item for item in errors))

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
            self.assertTrue((path / "narration-fr.txt").is_file())
            self.assertTrue((path / "research-dossier.md").is_file())
            self.assertTrue(any("fact-check is pending" in item for item in warnings))

    def test_multivoice_beats_compile_to_explicit_speaker_turns(self):
        brief = sample_brief()
        brief["multivoice_test_only"] = True
        brief["beats"][0]["character_id"] = "naya"
        with tempfile.TemporaryDirectory() as temp:
            path, _ = compile_episode(brief, Path(temp))
            payload = json.loads((path / "render-input.json").read_text())
            self.assertTrue(payload["multivoice_test_only"])
            self.assertEqual(payload["dialogue_segments"][0]["character_id"], "student_hustler")
            self.assertEqual(payload["dialogue_segments"][1]["character_id"], "naya")
            self.assertEqual(payload["dialogue_segments"][-1]["character_id"], "student_hustler")

    def test_secondary_dialogue_is_rejected_outside_test_mode(self):
        brief = sample_brief()
        brief["beats"][0]["character_id"] = "naya"
        with self.assertRaises(ValueError):
            compile_episode(brief, Path(tempfile.mkdtemp()))

    def test_explicit_character_assignments_are_preserved_for_renderer(self):
        brief = sample_brief()
        brief["character_assignments"] = ["naya", None, "max"]
        with tempfile.TemporaryDirectory() as temp:
            path, _ = compile_episode(brief, Path(temp))
            payload = json.loads((path / "render-input.json").read_text())
            self.assertEqual(payload["character_assignments"], ["naya", None, "max"])

    def test_invalid_or_main_character_cameo_assignments_are_rejected(self):
        for value in (["student_hustler"], ["unknown_character"], "naya"):
            with self.subTest(value=value):
                brief = sample_brief()
                brief["character_assignments"] = value
                errors, _ = validate_brief(brief)
                self.assertTrue(any("character_assignments" in item or "character_id" in item for item in errors))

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

    def test_missing_claim_type_defaults_to_general_during_compile(self):
        brief = sample_brief()
        del brief["claims"][0]["type"]
        with tempfile.TemporaryDirectory() as temp:
            path, _ = compile_episode(brief, Path(temp))
            dossier = (path / "research-dossier.md").read_text(encoding="utf-8")
            self.assertIn("### c1 — general", dossier)

    def test_non_string_style_is_rejected_without_crashing(self):
        brief = sample_brief()
        brief["style"] = ["explainer-2d"]
        errors, _ = validate_brief(brief)
        self.assertTrue(any("renderer style" in item for item in errors))

    def test_source_url_credentials_are_rejected(self):
        brief = sample_brief()
        brief["sources"][0]["url"] = "https://user:pass@example.gov/business"
        errors, _ = validate_brief(brief)
        self.assertTrue(any("embedded credentials" in item for item in errors))

    def test_completed_fact_check_requires_timezone_aware_timestamp(self):
        brief = sample_brief()
        brief["fact_check"] = {"status": "completed", "reviewer": "owner", "reviewed_at": "2026-12-18"}
        errors, _ = validate_brief(brief)
        self.assertTrue(any("ISO-8601 timestamp" in item for item in errors))

if __name__ == "__main__":
    unittest.main()
