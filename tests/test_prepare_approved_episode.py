import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.prepare_approved_episode import ROOT, main


def approved_brief():
    return {
        "episode_id": "test-evidence-episode",
        "title": "A Practical Explanation of a Specific Economic Mechanism",
        "pillar": "financial-literacy",
        "audience": "Beginners seeking reliable explanations",
        "angle": "Explain a specific mechanism with an original practical example.",
        "hook": "What changes when the underlying mechanism is misunderstood?",
        "cta": "Check the source and apply the framework carefully.",
        "style": "editorial",
        "sources": [{
            "id": "s1", "title": "Official explanatory material",
            "publisher": "Official Agency", "url": "https://www.sec.gov/example",
            "source_type": "official", "primary": True, "accessed_at": "2026-12-18"
        }],
        "claims": [{
            "id": "c1", "text": "The example illustrates a defined mechanism.",
            "type": "general", "source_ids": ["s1"]
        }],
        "beats": [{
            "narration": "A practical explanation should identify the mechanism, show how it works, and distinguish an illustrative example from a measured real-world result. Viewers should understand the limits of the example and know which source supports the factual statement.",
            "claim_ids": ["c1"]
        }],
        "fact_check": {
            "status": "completed", "reviewer": "test-reviewer",
            "reviewed_at": "2026-12-18T10:00:00+00:00", "claims_verified": True
        },
        "originality_review": {
            "reviewer": "test-reviewer", "reviewed_at": "2026-12-18T10:00:00+00:00",
            "original_angle": "This episode teaches a distinct mechanism using a fresh scenario and a different explanatory structure.",
            "viewer_value": "The viewer receives a concrete framework for interpreting the mechanism and identifying the limits of the example.",
            "transformation_notes": "The script uses original narration, an independently designed example, and original explanatory sequencing.",
            "checked_against_published_videos": True
        },
        "asset_rights": [{
            "asset_id": "original-visual", "origin": "Created in-house",
            "license": "Original work owned by the channel",
            "commercial_use_allowed": True, "evidence": "Source project and creation record"
        }],
        "rights_review": {
            "status": "completed", "reviewer": "test-reviewer",
            "reviewed_at": "2026-12-18T10:00:00+00:00", "all_assets_cleared": True
        },
        "editorial_plan": {
            "format": "CASE_STUDY",
            "viewer_promise": "Understand one realistic financial decision and the trade-offs involved.",
            "distinctive_value": "A worked example with explicit assumptions, alternative outcomes and a clear decision framework.",
            "previous_video_comparison": "This episode uses a case-study structure and a new example rather than another generic numbered list.",
            "visual_storytelling": "Animate the figures as the decision unfolds and show the consequences beside the narration.",
            "source_citation_plan": "Display the source beside each important figure and include full links in the description.",
            "financial_limits_and_risks": "State fees, assumptions, uncertainty, downside risks and explain that examples are not guaranteed outcomes.",
            "narrative_arc": ["HOOK", "CONTEXT", "EXPLANATION", "EXAMPLE", "IMPLICATION", "CTA"],
            "retention_devices": ["OPEN_LOOP", "CONCRETE_EXAMPLE", "VISUAL_REVEAL"],
            "voice_and_audio": {
                "language": "fr-FR",
                "narrator_direction": "Use a clear, warm, confident French narrator with deliberate pacing and expressive emphasis.",
                "brand_pronunciation": "Pronounce Wealth Factory consistently and naturally in the closing call to action.",
                "continuous_narration_checked": True,
                "silence_reviewed": True,
                "music_sfx_rights_reviewed": True,
                "human_review_required": True
            }
        }
    }


class ApprovedEpisodePreparationTests(unittest.TestCase):
    def test_valid_brief_compiles_from_the_same_reviewed_source(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as temp:
            temp_root = Path(temp)
            brief_path = temp_root / "brief.json"
            brief_path.write_text(json.dumps(approved_brief()), encoding="utf-8")
            output = temp_root / "output"
            with patch.object(sys, "argv", [
                "prepare_approved_episode.py", "--brief", str(brief_path),
                "--output", str(output)
            ]):
                self.assertEqual(main(), 0)
            render_input = output / "test-evidence-episode" / "render-input.json"
            payload = json.loads(render_input.read_text(encoding="utf-8"))
            self.assertEqual(payload["title"], approved_brief()["title"])
            self.assertTrue((output / "test-evidence-episode" / "editorial-plan.md").is_file())

    def test_incomplete_rights_declaration_blocks_preparation(self):
        brief = approved_brief()
        brief["asset_rights"][0]["commercial_use_allowed"] = False
        with tempfile.TemporaryDirectory(dir=ROOT) as temp:
            temp_root = Path(temp)
            brief_path = temp_root / "brief.json"
            brief_path.write_text(json.dumps(brief), encoding="utf-8")
            with patch.object(sys, "argv", [
                "prepare_approved_episode.py", "--brief", str(brief_path),
                "--output", str(temp_root / "output")
            ]):
                self.assertEqual(main(), 2)

    def test_missing_editorial_plan_blocks_render_preparation(self):
        brief = approved_brief()
        del brief["editorial_plan"]
        with tempfile.TemporaryDirectory(dir=ROOT) as temp:
            temp_root = Path(temp)
            brief_path = temp_root / "brief.json"
            brief_path.write_text(json.dumps(brief), encoding="utf-8")
            with patch.object(sys, "argv", [
                "prepare_approved_episode.py", "--brief", str(brief_path),
                "--output", str(temp_root / "output")
            ]):
                self.assertEqual(main(), 2)


if __name__ == "__main__":
    unittest.main()
