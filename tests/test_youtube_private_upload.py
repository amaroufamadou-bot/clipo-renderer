import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.youtube_private_upload import validate_release


class YouTubePrivateUploadValidationTests(unittest.TestCase):
    def make_release(self, root, approved=True, matching=True):
        release = root / "release-01"
        release.mkdir()
        video = release / "clipo-video.mp4"
        video.write_bytes(b"test-video-bytes")
        digest = hashlib.sha256(video.read_bytes()).hexdigest()
        metadata = {"title": "Verified title", "made_for_kids": False, "contains_synthetic_media": False}
        metadata_path = release / "metadata.json"
        metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
        metadata_digest = hashlib.sha256(metadata_path.read_bytes()).hexdigest()
        approval = {"technical_qa": "PASS", "score": 90, "video_sha256": digest, "metadata_sha256": metadata_digest, "reviewer": "operator"}
        qa = {"status": "PASS", "score": 90, "video_sha256": digest}
        human = {"approved": approved, "reviewer": "operator", "reviewed_at": "2026-12-18T10:00:00+00:00", "video_sha256": digest if matching else "0" * 64, "metadata_sha256": metadata_digest}
        for name, value in (("approval.json", approval), ("verification-report.json", qa), ("human-review.json", human)):
            (release / name).write_text(json.dumps(value), encoding="utf-8")
        return release

    def test_valid_release_passes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            release = self.make_release(root)
            metadata, approval, video = validate_release(release, root)
            self.assertEqual(metadata["title"], "Verified title")
            self.assertEqual(approval["reviewer"], "operator")
            self.assertTrue(video.is_file())

    def test_missing_human_approval_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            release = self.make_release(root, approved=False)
            with self.assertRaisesRegex(ValueError, "Human review"):
                validate_release(release, root)

    def test_mismatched_mp4_hash_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            release = self.make_release(root, matching=False)
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                validate_release(release, root)

    def test_metadata_tampering_after_approval_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            release = self.make_release(root)
            metadata_path = release / "metadata.json"
            metadata = json.loads(metadata_path.read_text())
            metadata["contains_synthetic_media"] = True
            metadata_path.write_text(json.dumps(metadata))
            with self.assertRaisesRegex(ValueError, "Metadata SHA-256 mismatch"):
                validate_release(release, root)

    def test_missing_qa_pass_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            release = self.make_release(root)
            qa = json.loads((release / "verification-report.json").read_text())
            qa["status"] = "FAIL"
            (release / "verification-report.json").write_text(json.dumps(qa))
            with self.assertRaisesRegex(ValueError, "Technical QA"):
                validate_release(release, root)


if __name__ == "__main__":
    unittest.main()
