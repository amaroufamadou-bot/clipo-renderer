import unittest
from wealth_factory.release_gate import validate_complete_release


def valid_inputs():
    brief = {
        "fact_check": {"status": "completed", "reviewer": "editor", "reviewed_at": "2026-12-30T10:00:00+00:00", "claims_verified": True},
        "originality_review": {
            "status": "completed",
            "original_angle": "A distinct angle with enough detail to explain the viewer problem and approach.",
            "viewer_value": "A useful practical takeaway with original synthesis and concrete steps for the intended audience.",
            "transformation_notes": "The material is independently structured and compared with prior published videos.",
            "checked_against_published_videos": True, "reviewer": "editor", "reviewed_at": "2026-12-30T10:00:00+00:00"
        },
        "asset_rights": [{"asset_id": "mascot", "origin": "Original approved mascot", "license": "Owned original asset", "evidence": "Repository source and authorship record", "commercial_use_allowed": True}],
        "rights_review": {"status": "completed", "reviewer": "editor", "reviewed_at": "2026-12-30T10:00:00+00:00", "all_assets_cleared": True},
        "editorial_plan": {"voice_and_audio": {"continuous_narration_checked": True, "silence_reviewed": True, "music_sfx_rights_reviewed": True}}
    }
    review = {"reviewer": "editor", "reviewed_at": "2026-12-30T10:00:00+00:00", "video_sha256": "a" * 64,
              "checklist": [{"id": i, "status": "PASS"} for i in range(1, 51)]}
    return brief, review


class CompleteReleaseGateTests(unittest.TestCase):
    def test_complete_review_passes(self):
        brief, review = valid_inputs()
        self.assertEqual(validate_complete_release(brief, review, "a" * 64), [])

    def test_pending_fact_check_blocks(self):
        brief, review = valid_inputs()
        brief["fact_check"]["status"] = "pending"
        self.assertTrue(any("fact-check" in x.lower() for x in validate_complete_release(brief, review, "a" * 64)))

    def test_empty_asset_rights_blocks(self):
        brief, review = valid_inputs()
        brief["asset_rights"] = []
        self.assertTrue(any("asset_rights" in x for x in validate_complete_release(brief, review, "a" * 64)))

    def test_unreviewed_audio_blocks(self):
        brief, review = valid_inputs()
        brief["editorial_plan"]["voice_and_audio"]["music_sfx_rights_reviewed"] = False
        self.assertTrue(any("music_sfx_rights_reviewed" in x for x in validate_complete_release(brief, review, "a" * 64)))

    def test_missing_checklist_item_blocks(self):
        brief, review = valid_inputs()
        review["checklist"].pop()
        self.assertTrue(any("exactly 50" in x for x in validate_complete_release(brief, review, "a" * 64)))

    def test_fix_item_blocks(self):
        brief, review = valid_inputs()
        review["checklist"][10]["status"] = "FIX"
        self.assertTrue(any("marked FIX" in x for x in validate_complete_release(brief, review, "a" * 64)))

    def test_critical_na_blocks(self):
        brief, review = valid_inputs()
        review["checklist"][28] = {"id": 29, "status": "N/A", "note": "not applicable"}
        self.assertTrue(any("cannot be N/A" in x for x in validate_complete_release(brief, review, "a" * 64)))

    def test_hash_mismatch_blocks(self):
        brief, review = valid_inputs()
        self.assertTrue(any("exact MP4 SHA-256" in x for x in validate_complete_release(brief, review, "b" * 64)))


if __name__ == "__main__":
    unittest.main()
