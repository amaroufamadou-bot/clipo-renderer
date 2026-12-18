import unittest

from scripts.approve_release import report_allows_release


class HumanApprovalGateTests(unittest.TestCase):
    def test_technical_pass_can_be_considered_for_human_review(self):
        self.assertTrue(report_allows_release({"status": "PASS", "human_review_required": True}))

    def test_review_and_fail_are_never_eligible(self):
        self.assertFalse(report_allows_release({"status": "REVIEW", "human_review_required": True}))
        self.assertFalse(report_allows_release({"status": "FAIL", "human_review_required": True}))

    def test_missing_status_is_blocked(self):
        self.assertFalse(report_allows_release({"human_review_required": True}))

    def test_invalid_report_configuration_is_blocked(self):
        self.assertFalse(report_allows_release({"status": "PASS", "human_review_required": False}))


if __name__ == "__main__":
    unittest.main()
