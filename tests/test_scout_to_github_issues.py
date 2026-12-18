import unittest

from scripts.scout_to_github_issues import candidate_issue_payload


class ScoutIssueTests(unittest.TestCase):
    def test_candidate_is_marked_unverified(self):
        title, body = candidate_issue_payload({
            "title": "Small business cash flow report",
            "url": "https://example.org/report",
            "publisher": "Example Research",
            "pillar": "business-building",
            "score": 65,
            "summary": "A report about small business cash flow.",
        })
        self.assertIn("[Topic candidate]", title)
        self.assertIn("UNVERIFIED", body)
        self.assertIn("wf-source-url:https://example.org/report", body)
        self.assertIn("does not generate a script", body)

    def test_rejects_non_https_source(self):
        with self.assertRaises(ValueError):
            candidate_issue_payload({"title": "Unsafe", "url": "http://example.org"})


if __name__ == "__main__":
    unittest.main()
