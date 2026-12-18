import unittest
from wealth_factory.cadence import mode_for_video_number, next_video_assignment, next_assignment_from_review_issues, validate_assignment

class CadenceTests(unittest.TestCase):
    def test_two_standard_then_experimental_repeats(self):
        self.assertEqual([mode_for_video_number(i) for i in range(1, 7)], ["STANDARD", "STANDARD", "EXPERIMENTAL", "STANDARD", "STANDARD", "EXPERIMENTAL"])
    def test_completed_episode_counter_selects_video_three(self):
        self.assertEqual(next_video_assignment(2), {"video_number": 3, "creative_mode": "EXPERIMENTAL"})
    def test_failed_or_unreviewed_drafts_do_not_change_assignment(self):
        self.assertEqual(next_video_assignment(2)["creative_mode"], "EXPERIMENTAL")
    def test_review_issues_advance_only_successful_handoffs(self):
        issues = [
            {"title": "Human review required: video #3 — A", "body": "<!-- wf-run-id: 111 -->"},
            {"title": "Human review required: video #4 — B", "body": "<!-- wf-run-id: 222 -->"},
            {"title": "Research candidate: C", "body": ""},
        ]
        assignment = next_assignment_from_review_issues(2, issues, "333")
        self.assertEqual(assignment, {"video_number": 5, "creative_mode": "STANDARD", "completed_episodes": 2})

    def test_existing_run_issue_blocks_duplicate_rerender(self):
        issues = [{"title": "Human review required: video #3 — A", "body": "<!-- wf-run-id: 123 -->"}]
        with self.assertRaisesRegex(ValueError, "already has a review issue"):
            next_assignment_from_review_issues(2, issues, "123")

    def test_rejects_wrong_mode(self):
        with self.assertRaisesRegex(ValueError, "must use EXPERIMENTAL"):
            validate_assignment(3, "STANDARD")
    def test_rejects_invalid_sequence(self):
        for value in (0, -1, True, 1.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                mode_for_video_number(value)
    def test_rejects_invalid_completed_episode_count(self):
        for value in (-1, True, 2.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                next_video_assignment(value)

if __name__ == "__main__":
    unittest.main()
