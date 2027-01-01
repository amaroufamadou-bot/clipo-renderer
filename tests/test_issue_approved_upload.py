import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys

from scripts.prepare_issue_approved_upload import main


class IssueApprovedUploadTests(unittest.TestCase):
    def fixture(self, root, label="youtube-private-approved", sender_type="User", state="open", qa_status="PASS", classification="false"):
        artifact = root / "artifact"
        episode = artifact / "work" / "episode-01"
        episode.mkdir(parents=True)
        video = episode / "clipo-video.mp4"
        video.write_bytes(b"approved-video")
        digest = hashlib.sha256(video.read_bytes()).hexdigest()
        brief_dir = artifact / "work" / "approved" / "episode-01"
        brief_dir.mkdir(parents=True)
        brief = {"editorial_plan": {"voice_and_audio": {}}}
        (brief_dir / "source-brief.json").write_text(json.dumps(brief), encoding="utf-8")
        (episode / "metadata.json").write_text(json.dumps({"title": "Original finance explainer"}), encoding="utf-8")
        (episode / "verification-contact-sheet.jpg").write_bytes(b"contact-sheet")
        (episode / "verification-report.json").write_text(json.dumps({"status": qa_status, "score": 92, "video_sha256": digest}), encoding="utf-8")
        clearance = {
            "fact_check": {"status": "completed", "reviewer": "human-reviewer", "reviewed_at": "2026-12-30T10:00:00+00:00", "claims_verified": True},
            "originality_review": {"status": "completed", "original_angle": "A distinct original angle with sufficient detail to explain the viewer problem and approach.", "viewer_value": "A useful practical takeaway with original synthesis and concrete steps for the intended audience.", "transformation_notes": "The material is independently structured and compared with prior published videos.", "checked_against_published_videos": True, "reviewer": "human-reviewer", "reviewed_at": "2026-12-30T10:00:00+00:00"},
            "asset_rights": [{"asset_id": "mascot", "origin": "Original", "license": "Owned", "evidence": "Original asset source record", "commercial_use_allowed": True}],
            "rights_review": {"status": "completed", "reviewer": "human-reviewer", "reviewed_at": "2026-12-30T10:00:00+00:00", "all_assets_cleared": True},
            "voice_and_audio": {"continuous_narration_checked": True, "silence_reviewed": True, "music_sfx_rights_reviewed": True}
        }
        review = {"reviewer": "human-reviewer", "reviewed_at": "2026-12-30T10:00:00+00:00", "video_sha256": digest, "clearance": clearance, "checklist": [{"id": i, "status": "PASS"} for i in range(1, 51)]}
        body = (
            "<!-- wf-run-id: 123456 -->\n"
            "<!-- wf-artifact: wealth-factory-1-1 -->\n"
            f"<!-- wf-made-for-kids: {classification} -->\n"
            "<!-- wf-contains-synthetic-media: false -->\n"
            "<!-- wf-release-review-json:\n" + json.dumps(review) + "\n-->"
        )
        event = {
            "label": {"name": label},
            "sender": {"type": sender_type, "login": "human-reviewer"},
            "issue": {
                "number": 123,
                "state": state,
                "title": "Human review required: episode-01 — Original finance explainer",
                "body": body,
            },
        }
        event_path = root / "event.json"
        event_path.write_text(json.dumps(event), encoding="utf-8")
        return artifact, event_path

    def run_helper(self, root, **kwargs):
        artifact, event = self.fixture(root, **kwargs)
        release_root = root / "releases"
        old_argv = sys.argv
        try:
            sys.argv = ["prepare_issue_approved_upload.py", "--event", str(event), "--artifact-root", str(artifact), "--release-root", str(release_root), "--reviewer", "human-reviewer"]
            return main(), release_root
        finally:
            sys.argv = old_argv

    def test_human_approval_builds_hash_bound_package(self):
        with tempfile.TemporaryDirectory() as temp:
            result, root = self.run_helper(Path(temp))
            self.assertEqual(result, 0)
            release = root / "issue-123"
            human = json.loads((release / "human-review.json").read_text())
            metadata = json.loads((release / "metadata.json").read_text())
            self.assertTrue(human["approved"])
            self.assertEqual(human["reviewer"], "human-reviewer")
            self.assertIs(metadata["made_for_kids"], False)
            self.assertIs(metadata["contains_synthetic_media"], False)
            approval = json.loads((release / "approval.json").read_text())
            self.assertEqual(approval["metadata_sha256"], hashlib.sha256((release / "metadata.json").read_bytes()).hexdigest())
            self.assertTrue((release / "clipo-video.mp4").is_file())
            self.assertTrue((release / "source-brief.json").is_file())

    def test_app_library_approval_builds_hash_bound_package(self):
        with tempfile.TemporaryDirectory() as temp:
            result, root = self.run_helper(Path(temp), label="wealth-factory-app-approved")
            self.assertEqual(result, 0)
            self.assertTrue((root / "issue-123" / "clipo-video.mp4").is_file())

    def test_wrong_label_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp, self.assertRaises(SystemExit):
            self.run_helper(Path(temp), label="research-approved")

    def test_bot_approval_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp, self.assertRaises(SystemExit):
            self.run_helper(Path(temp), sender_type="Bot")

    def test_failed_qa_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp, self.assertRaises(SystemExit):
            self.run_helper(Path(temp), qa_status="FAIL")

    def test_missing_audience_classification_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp, self.assertRaises(SystemExit):
            self.run_helper(Path(temp), classification="SET_TRUE_OR_FALSE")

    def test_missing_synthetic_media_classification_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            artifact, event = self.fixture(Path(temp))
            data = json.loads(event.read_text())
            data["issue"]["body"] = data["issue"]["body"].replace("<!-- wf-contains-synthetic-media: false -->", "<!-- wf-contains-synthetic-media: SET_TRUE_OR_FALSE -->")
            event.write_text(json.dumps(data))
            old_argv = sys.argv
            try:
                sys.argv = ["prepare_issue_approved_upload.py", "--event", str(event), "--artifact-root", str(artifact), "--release-root", str(Path(temp) / "releases"), "--reviewer", "human-reviewer"]
                with self.assertRaises(SystemExit):
                    main()
            finally:
                sys.argv = old_argv


if __name__ == "__main__":
    unittest.main()
