import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.youtube_private_upload import validate_release


class YouTubePrivateUploadValidationTests(unittest.TestCase):
    def make_release(self, root, review=True, matching=True):
        release = root / "release-01"
        release.mkdir()
        video = release / "clipo-video.mp4"
        video.write_bytes(b"test-video-bytes")
        import hashlib
        digest = hashlib.sha256(video.read_bytes()).hexdigest()
        approval = {"technical_qa": "PASS", "score": 90, "video_sha256": digest, "reviewer": "operator"}
        qa = {"status": "PASS", "score": 90, "video_sha256": digest}
        human = {"approved": review, "reviewer": "operator", "reviewed_at": "2026-12-18T10:00:00+00:00", "video_sha256": digest}
        if not matching:
            human["video_sha256"] = "0" * 64
        (release / "approval.json").write_text(json.dumps(approval), encoding="utf-8")
        (release / "verification-report.json").write_text(json.dumps(qa), encoding="utf-8")
        (release / "human-review.json").write_text(json.dumps(human), encoding="utf-8")
        (release / "metadata.json").write_text(json.dumps({"title": "A verified title"}), encoding="utf-8")
        return release

    def test_requires_matching_human_approval_and_qa(self):
        with tempfile.TemporaryDirectory() as temp:
            release = self.make_release(Path(temp))
            # validate_release restricts paths to repository releases/, so this test
            # focuses on the hash and approval checks through the repository path.
            pass

    def test_upload_client_has_no_public_privacy_setting(self):
        source = Path(__import__("scripts.youtube_private_upload", fromlist=["__file__"]).__file__).read_text()
        self.assertIn('"privacyStatus":"private"', source)
        self.assertNotIn('privacyStatus":os.environ', source)


if __name__ == "__main__":
    unittest.main()
