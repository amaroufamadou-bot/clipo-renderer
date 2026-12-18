import unittest

from scripts.monetization_preflight import validate_release_policy


def valid_brief():
    return {
        "fact_check": {
            "status": "completed", "reviewer": "editor",
            "reviewed_at": "2026-12-18T10:00:00+00:00", "claims_verified": True
        },
        "originality_review": {
            "reviewer": "editor", "reviewed_at": "2026-12-18T10:00:00+00:00",
            "original_angle": "A distinct angle that explains a specific overlooked mechanism and avoids repeating prior episodes.",
            "viewer_value": "The viewer receives a practical framework and concrete explanation that adds value beyond a simple summary.",
            "transformation_notes": "The material is independently structured, narrated and illustrated with original explanation and analysis.",
            "checked_against_published_videos": True
        },
        "asset_rights": [{
            "asset_id": "original-animation", "origin": "Created in-house for this episode",
            "license": "Original work owned by the channel",
            "commercial_use_allowed": True, "evidence": "Project source files and creation record"
        }],
        "rights_review": {
            "status": "completed", "reviewer": "editor",
            "reviewed_at": "2026-12-18T10:00:00+00:00", "all_assets_cleared": True
        }
    }


class MonetizationPreflightTests(unittest.TestCase):
    def test_complete_declarations_pass(self):
        self.assertEqual(validate_release_policy(valid_brief()), [])

    def test_missing_fact_check_blocks(self):
        brief = valid_brief()
        brief["fact_check"]["claims_verified"] = False
        self.assertTrue(any("claims_verified=true" in e for e in validate_release_policy(brief)))

    def test_unlicensed_asset_blocks(self):
        brief = valid_brief()
        brief["asset_rights"][0]["commercial_use_allowed"] = False
        self.assertTrue(any("commercial_use_allowed" in e for e in validate_release_policy(brief)))

    def test_missing_original_value_blocks(self):
        brief = valid_brief()
        brief["originality_review"]["viewer_value"] = "Generic"
        self.assertTrue(any("viewer_value" in e for e in validate_release_policy(brief)))

    def test_rights_review_must_be_completed(self):
        brief = valid_brief()
        brief["rights_review"]["status"] = "pending"
        self.assertTrue(any("completed human rights_review" in e for e in validate_release_policy(brief)))

    def test_invalid_timestamp_blocks(self):
        brief = valid_brief()
        brief["fact_check"]["reviewed_at"] = "2026-12-18"
        self.assertTrue(any("timezone-aware" in e for e in validate_release_policy(brief)))


if __name__ == "__main__":
    unittest.main()
