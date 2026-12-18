import json
import unittest
from unittest.mock import patch
from scripts.prepare_production_issue import prepare

SOURCE = "https://www.sec.gov/news/press-release"
SOURCE_SHA = "a" * 64
CONFIG = {"allowed_domains": ["www.sec.gov"]}

def valid_payload():
    narration = " ".join(
        f"Sentence {i} explains a distinct financial concept with a useful practical example."
        for i in range(1, 12)
    )
    return {
        "source_sha256": SOURCE_SHA,
        "episode": {
            "title": "A practical guide to cash flow",
            "hook": "A profitable business can still run out of cash.",
            "script": narration,
            "cta": "Follow Wealth Factory for more practical financial education.",
            "style": "editorial",
        },
        "policy": {
            "source_url": SOURCE, "source_sha256": SOURCE_SHA,
            "fact_check": {"status": "completed", "reviewer": "human editor",
                           "reviewed_at": "2026-12-18T10:00:00+00:00", "claims_verified": True},
            "originality_review": {
                "reviewer": "human editor", "reviewed_at": "2026-12-18T10:00:00+00:00",
                "original_angle": "A distinct angle that explains a specific overlooked mechanism and avoids repeating prior episodes.",
                "viewer_value": "The viewer receives a practical framework and concrete explanation that adds value beyond a simple summary.",
                "transformation_notes": "The material is independently structured, narrated and illustrated with original explanation and analysis.",
                "checked_against_published_videos": True,
            },
            "asset_rights": [{
                "asset_id": "original-animation", "origin": "Created in-house for this episode",
                "license": "Original work owned by the channel", "commercial_use_allowed": True,
                "evidence": "Project source files and creation record",
            }],
            "rights_review": {"status": "completed", "reviewer": "human editor",
                              "reviewed_at": "2026-12-18T10:00:00+00:00", "all_assets_cleared": True},
        },
    }

def event_for(payload, label="production-approved"):
    return {
        "action": "labeled", "label": {"name": label},
        "issue": {
            "state": "open", "number": 123, "title": "Editorial draft review: Cash flow",
            "body": (
                f"Source: {SOURCE}\n<!-- wf-editorial-draft-source:{SOURCE} -->\n"
                "<!-- WF_PRODUCTION_BRIEF_START -->\n" + json.dumps(payload) +
                "\n<!-- WF_PRODUCTION_BRIEF_END -->"
            ),
        },
    }

class PrepareProductionIssueTests(unittest.TestCase):
    def setUp(self):
        patcher = patch("scripts.prepare_production_issue.fetch_article", return_value={"url": SOURCE, "sha256": SOURCE_SHA})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_complete_reviewed_brief_is_prepared(self):
        episode, policy = prepare(event_for(valid_payload()), CONFIG)
        self.assertEqual(episode["source_url"], SOURCE)
        self.assertEqual(policy["source_sha256"], SOURCE_SHA)
        self.assertEqual(episode["style"], "editorial")

    def test_wrong_label_blocks(self):
        with self.assertRaisesRegex(ValueError, "production-approved"):
            prepare(event_for(valid_payload(), "research-approved"), CONFIG)

    def test_missing_fact_check_blocks(self):
        payload = valid_payload()
        payload["policy"]["fact_check"]["claims_verified"] = False
        with self.assertRaisesRegex(ValueError, "Policy preflight blocked"):
            prepare(event_for(payload), CONFIG)

    def test_live_source_hash_mismatch_blocks(self):
        with patch("scripts.prepare_production_issue.fetch_article", return_value={"url": SOURCE, "sha256": "b" * 64}):
            with self.assertRaisesRegex(ValueError, "does not match the live retrieved source"):
                prepare(event_for(valid_payload()), CONFIG)

    def test_source_redirect_blocks(self):
        with patch("scripts.prepare_production_issue.fetch_article", return_value={"url": "https://www.sec.gov/other", "sha256": SOURCE_SHA}):
            with self.assertRaisesRegex(ValueError, "redirected to a different URL"):
                prepare(event_for(valid_payload()), CONFIG)

    def test_source_hash_mismatch_blocks(self):
        payload = valid_payload()
        payload["policy"]["source_sha256"] = "b" * 64
        with self.assertRaisesRegex(ValueError, "exact source URL and SHA-256"):
            prepare(event_for(payload), CONFIG)

    def test_missing_originality_value_blocks(self):
        payload = valid_payload()
        payload["policy"]["originality_review"]["viewer_value"] = "Generic"
        with self.assertRaisesRegex(ValueError, "Policy preflight blocked"):
            prepare(event_for(payload), CONFIG)

    def test_unlicensed_asset_blocks(self):
        payload = valid_payload()
        payload["policy"]["asset_rights"][0]["commercial_use_allowed"] = False
        with self.assertRaisesRegex(ValueError, "Policy preflight blocked"):
            prepare(event_for(payload), CONFIG)

    def test_issue_must_be_open(self):
        event = event_for(valid_payload())
        event["issue"]["state"] = "closed"
        with self.assertRaisesRegex(ValueError, "remain open"):
            prepare(event, CONFIG)

if __name__ == "__main__":
    unittest.main()
