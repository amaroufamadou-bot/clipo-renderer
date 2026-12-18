import hashlib
import tempfile
import unittest
from pathlib import Path

from scripts.run_local import qa_is_approved


class LocalReleaseGateTests(unittest.TestCase):
    def test_only_pass_with_success_exit_code_is_approved(self):
        self.assertTrue(qa_is_approved({"status": "PASS", "score": 92, "human_review_required": True, "video_sha256": "a" * 64}, 0))

    def test_review_is_blocked_even_with_success_exit_code(self):
        self.assertFalse(qa_is_approved({"status": "REVIEW", "score": 72}, 0))

    def test_fail_is_blocked(self):
        self.assertFalse(qa_is_approved({"status": "FAIL", "score": 40}, 1))

    def test_pass_is_blocked_when_verifier_process_fails(self):
        self.assertFalse(qa_is_approved({"status": "PASS", "score": 92}, 1))

    def test_missing_status_is_blocked(self):
        self.assertFalse(qa_is_approved({"score": 99}, 0))

    def test_pass_requires_hash_and_human_review_flag(self):
        self.assertFalse(qa_is_approved({"status": "PASS", "score": 92}, 0))
        self.assertFalse(qa_is_approved({"status": "PASS", "score": 92,
                                         "human_review_required": True, "video_sha256": "bad"}, 0))

    def test_pass_is_bound_to_exact_video_hash(self):
        with tempfile.TemporaryDirectory() as temp:
            video = Path(temp) / "video.mp4"
            video.write_bytes(b"rendered video")
            correct = hashlib.sha256(video.read_bytes()).hexdigest()
            report = {"status": "PASS", "score": 92, "human_review_required": True,
                      "video_sha256": correct}
            self.assertTrue(qa_is_approved(report, 0, video))
            report["video_sha256"] = hashlib.sha256(b"different video").hexdigest()
            self.assertFalse(qa_is_approved(report, 0, video))

if __name__ == "__main__":
    unittest.main()
