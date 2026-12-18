import unittest

from scripts.scout_to_github_issues import candidate_issue_payload, validate_candidate_source_url


ALLOWED = {"www.consumerfinance.gov", "www.federalreserve.gov", "www.sec.gov"}


class ScoutIssueTests(unittest.TestCase):
    def test_candidate_is_marked_unverified(self):
        title, body = candidate_issue_payload({
            "title": "Small business cash flow report",
            "url": "https://www.sec.gov/report",
            "publisher": "Example Research",
            "pillar": "business-building",
            "score": 65,
            "summary": "A report about small business cash flow.",
        }, ALLOWED)
        self.assertIn("[Topic candidate]", title)
        self.assertIn("UNVERIFIED", body)
        self.assertIn("wf-source-url:https://www.sec.gov/report", body)
        self.assertIn("does not generate a script", body)

    def test_accepts_database_candidate_source_url_field(self):
        title, body = candidate_issue_payload({
            "title": "Official consumer finance report",
            "source_url": "https://www.consumerfinance.gov/report",
            "publisher": "Agency",
            "pillar": "financial-literacy",
            "score": 70,
            "summary": "Official research summary.",
            "published_at": "2026-12-18T10:00:00+00:00",
        }, ALLOWED)
        self.assertIn("[Topic candidate]", title)
        self.assertIn("wf-source-url:https://www.consumerfinance.gov/report", body)

    def test_rejects_non_https_source(self):
        with self.assertRaises(ValueError):
            candidate_issue_payload({"title": "Unsafe", "url": "http://www.sec.gov/report"}, ALLOWED)

    def test_rejects_unlisted_host(self):
        with self.assertRaises(ValueError):
            validate_candidate_source_url("https://example.org/report", ALLOWED)

    def test_rejects_subdomain_not_explicitly_allowlisted(self):
        with self.assertRaises(ValueError):
            validate_candidate_source_url("https://fake.www.sec.gov/report", ALLOWED)

    def test_rejects_credentials_and_nonstandard_ports(self):
        for url in (
            "https://user:pass@www.sec.gov/report",
            "https://www.sec.gov:8443/report",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                validate_candidate_source_url(url, ALLOWED)

    def test_accepts_explicitly_allowlisted_host_only(self):
        self.assertEqual(
            validate_candidate_source_url("https://www.sec.gov/news/press", ALLOWED),
            "https://www.sec.gov/news/press",
        )


if __name__ == "__main__":
    unittest.main()
