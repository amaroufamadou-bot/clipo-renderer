import json
import tempfile
import unittest
from pathlib import Path

from wealth_factory.research import ArticleText, save_research_package, validate_source_url


class ResearchSafetyTests(unittest.TestCase):
    def test_exact_allowlisted_https_host_passes(self):
        self.assertEqual(
            validate_source_url("https://www.sec.gov/news/example", {"www.sec.gov"}),
            "https://www.sec.gov/news/example",
        )

    def test_subdomain_not_implicitly_allowed(self):
        with self.assertRaises(ValueError):
            validate_source_url("https://fake.sec.gov/news", {"www.sec.gov"})

    def test_http_and_credentials_are_rejected(self):
        for url in ("http://www.sec.gov/news", "https://user:pass@www.sec.gov/news"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                validate_source_url(url, {"www.sec.gov"})

    def test_nonstandard_port_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_source_url("https://www.sec.gov:8443/news", {"www.sec.gov"})

    def test_html_extractor_normalizes_whitespace_and_skips_active_content(self):
        parser = ArticleText()
        parser.feed("<html><nav>Menu</nav><main>Hello   \n world <b>again</b></main><script>secret()</script></html>")
        self.assertEqual(parser.text(), "Hello world again")
        self.assertNotIn("Menu", parser.text())
        self.assertNotIn("secret", parser.text())

    def test_snapshot_is_valid_json_with_real_trailing_newline(self):
        package = {"status": "UNVERIFIED_SOURCE_SNAPSHOT", "source": {"text": "Evidence"}}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "source.json"
            save_research_package(package, path)
            raw = path.read_bytes()
            self.assertTrue(raw.endswith(b"\n"))
            self.assertEqual(json.loads(raw), package)


if __name__ == "__main__":
    unittest.main()
