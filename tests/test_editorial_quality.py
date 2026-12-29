import unittest

from wealth_factory.editorial_quality import validate_editorial_quality


def valid_plan():
    return {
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
                "human_review_required": True,
            },
        }
    }


class EditorialQualityTests(unittest.TestCase):
    def test_complete_plan_passes(self):
        self.assertEqual(validate_editorial_quality(valid_plan()), [])

    def test_pending_audio_checks_are_allowed_only_with_human_review_required(self):
        brief = valid_plan()
        voice = brief["editorial_plan"]["voice_and_audio"]
        voice["continuous_narration_checked"] = False
        voice["silence_reviewed"] = False
        voice["music_sfx_rights_reviewed"] = False
        self.assertEqual(validate_editorial_quality(brief), [])
        voice["human_review_required"] = False
        errors = validate_editorial_quality(brief)
        self.assertTrue(any("human_review_required" in error for error in errors))

    def test_missing_retention_and_financial_risks_block(self):
        brief = valid_plan()
        brief["editorial_plan"]["retention_devices"] = ["OPEN_LOOP"]
        brief["editorial_plan"]["financial_limits_and_risks"] = ""
        errors = validate_editorial_quality(brief)
        self.assertTrue(any("two distinct retention_devices" in error for error in errors))
        self.assertTrue(any("financial_limits_and_risks" in error for error in errors))

    def test_narrative_must_open_with_hook_and_end_with_cta(self):
        brief = valid_plan()
        brief["editorial_plan"]["narrative_arc"] = ["CONTEXT", "EXPLANATION", "EXAMPLE", "CTA"]
        errors = validate_editorial_quality(brief)
        self.assertTrue(any("begin with HOOK" in error for error in errors))

    def test_voice_language_and_brand_pronunciation_are_checked(self):
        brief = valid_plan()
        brief["editorial_plan"]["voice_and_audio"]["language"] = "en-US"
        errors = validate_editorial_quality(brief)
        self.assertTrue(any("fr-FR" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
