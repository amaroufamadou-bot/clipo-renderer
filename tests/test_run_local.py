import unittest

from scripts.run_local import qa_is_approved


class LocalReleaseGateTests(unittest.TestCase):
    def test_only_pass_with_success_exit_code_is_approved(self):
        self.assertTrue(qa_is_approved({"status": "PASS", "score": 92}, 0))

    def test_review_is_blocked_even_with_success_exit_code(self):
        self.assertFalse(qa_is_approved({"status": "REVIEW", "score": 72}, 0))

    def test_fail_is_blocked(self):
        self.assertFalse(qa_is_approved({"status": "FAIL", "score": 40}, 1))

    def test_pass_is_blocked_when_verifier_process_fails(self):
        self.assertFalse(qa_is_approved({"status": "PASS", "score": 92}, 1))

    def test_missing_status_is_blocked(self):
        self.assertFalse(qa_is_approved({"score": 99}, 0))


if __name__ == "__main__":
    unittest.main()
