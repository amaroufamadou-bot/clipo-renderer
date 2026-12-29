import unittest

from scripts.scout_to_github_issues import candidate_issue_payload, scout_exit_code


class ScoutIssueTests(unittest.TestCase):
    def test_partial_feed_outage_keeps_scout_workflow_successful(self):
        self.assertEqual(scout_exit_code({
            "feeds": 3, "successful_feeds": 2, "rejected_feeds": [{"error": "HTTP 403"}]
        }), 0)

    def test_all_feed_outages_fail_scout_workflow(self):
        self.assertEqual(scout_exit_code({
            "feeds": 3, "successful_feeds": 0, "rejected_feeds": [{"error": "HTTP 403"}]
        }), 1)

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

    def test_accepts_database_candidate_source_url_field(self):
        title, body = candidate_issue_payload({
            "title": "Official consumer finance report",
            "source_url": "https://agency.example/report",
            "publisher": "Agency",
            "pillar": "financial-literacy",
            "score": 70,
            "summary": "Official research summary.",
            "published_at": "2026-12-18T10:00:00+00:00",
        })
        self.assertIn("[Topic candidate]", title)
        self.assertIn("wf-source-url:https://agency.example/report", body)

    def test_rejects_non_https_source(self):
        with self.assertRaises(ValueError):
            candidate_issue_payload({"title": "Unsafe", "url": "http://example.org"})


if __name__ == "__main__":
    unittest.main()
