import unittest
from pathlib import Path
from scripts.prepare_candidate_issue import prepare

class CandidateIssuePreparationTests(unittest.TestCase):
    def setUp(self):
        self.config = {"allowed_domains": ["www.sec.gov"]}
        self.event = {
            "action": "labeled", "label": {"name": "research-approved"},
            "issue": {
                "state": "open", "number": 42,
                "html_url": "https://github.com/example/repo/issues/42",
                "title": "[Topic candidate] SEC report on investor education",
                "body": "\n".join([
                    "- Publisher: U.S. Securities and Exchange Commission",
                    "<!-- wf-source-url:https://www.sec.gov/news/example -->",
                ]),
            },
        }

    def test_human_label_and_allowlisted_source_pass(self):
        result = prepare(self.event, self.config)
        self.assertEqual(result["candidate_issue_number"], 42)
        self.assertEqual(result["publisher"], "U.S. Securities and Exchange Commission")
        self.assertEqual(result["status"], "HUMAN_SELECTED_FOR_RESEARCH")

    def test_other_label_is_rejected(self):
        self.event["label"]["name"] = "approved"
        with self.assertRaises(ValueError):
            prepare(self.event, self.config)

    def test_unallowlisted_source_is_rejected(self):
        self.event["issue"]["body"] = "- Publisher: Agency\n<!-- wf-source-url:https://attacker.example/report -->"
        with self.assertRaises(ValueError):
            prepare(self.event, self.config)

    def test_unknown_publisher_is_rejected(self):
        self.event["issue"]["body"] = "- Publisher: Unknown\n<!-- wf-source-url:https://www.sec.gov/news/example -->"
        with self.assertRaises(ValueError):
            prepare(self.event, self.config)

    def test_workflow_uses_real_github_context_expressions(self):
        workflow = (Path(__file__).resolve().parents[1] / ".github" / "workflows" / "approved-topic-draft.yml").read_text(encoding="utf-8")
        self.assertIn("${{ github.token }}", workflow)
        self.assertIn("${{ github.event.issue.number }}", workflow)
        self.assertNotIn("\\${{", workflow)

if __name__ == "__main__":
    unittest.main()
