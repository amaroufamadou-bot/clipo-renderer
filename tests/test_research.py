import unittest

from wealth_factory.research import ArticleText, validate_source_url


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

    def test_html_extractor_skips_scripts_and_navigation(self):
        parser = ArticleText()
        parser.feed("<html><nav>Menu</nav><main>Hello <b>world</b></main><script>secret()</script></html>")
        self.assertIn("Hello world", parser.text())
        self.assertNotIn("Menu", parser.text())
        self.assertNotIn("secret", parser.text())


if __name__ == "__main__":
    unittest.main()
