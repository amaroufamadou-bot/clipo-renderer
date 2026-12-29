import datetime as dt
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from wealth_factory.scout import classify_item, parse_feed, scout, _fetch_feed, _validate_feed_url, _AllowlistedRedirectHandler
from wealth_factory.ops import add_topic, connect


RSS = b"""<?xml version="1.0"?>
<rss version="2.0"><channel><item>
<title>New small business training and jobs report</title>
<description>Research on skills, employment and small business support.</description>
<link>https://agency.example/research/123</link>
<pubDate>Fri, 18 Dec 2026 10:00:00 GMT</pubDate>
</item></channel></rss>"""


class TopicScoutTests(unittest.TestCase):
    def test_parses_rss_and_classifies_topic(self):
        items = parse_feed(RSS, "https://agency.example/feed.xml", "Agency")
        self.assertEqual(len(items), 1)
        result = classify_item(items[0], dt.datetime(2026, 12, 18, tzinfo=dt.timezone.utc))
        self.assertEqual(result["pillar"], "income-skills")
        self.assertGreaterEqual(result["score"], 35)
        self.assertEqual(result["status"], "candidate")

    def test_rejects_non_allowlisted_feed_url(self):
        with self.assertRaises(ValueError):
            _fetch_feed("https://not-allowed.example/feed", {"agency.example"})

    def test_scout_stores_and_deduplicates_candidates(self):
        config = {
            "allowed_domains": ["agency.example"],
            "feeds": [{"url": "https://agency.example/feed.xml", "publisher": "Agency"}]
        }
        with tempfile.TemporaryDirectory() as temp:
            db = Path(temp) / "scout.sqlite3"
            with patch("wealth_factory.scout._fetch_feed", return_value=RSS):
                first = scout(config, db, dt.datetime(2026, 12, 18, tzinfo=dt.timezone.utc))
                second = scout(config, db, dt.datetime(2026, 12, 18, tzinfo=dt.timezone.utc))
            self.assertEqual(first["new_candidates"], 1)
            self.assertEqual(second["new_candidates"], 0)
            self.assertEqual(first["candidates"][0]["status"], "candidate")

    def test_partial_feed_outage_preserves_successful_feed_results(self):
        config = {
            "allowed_domains": ["agency.example", "blocked.example"],
            "feeds": [
                {"url": "https://agency.example/feed.xml", "publisher": "Agency"},
                {"url": "https://blocked.example/feed.xml", "publisher": "Blocked"},
            ],
        }
        with tempfile.TemporaryDirectory() as temp:
            db = Path(temp) / "scout.sqlite3"
            def fetch(url, allowed):
                if "blocked.example" in url:
                    raise ValueError("HTTP Error 403: Forbidden")
                return RSS
            with patch("wealth_factory.scout._fetch_feed", side_effect=fetch):
                result = scout(config, db, dt.datetime(2026, 12, 18, tzinfo=dt.timezone.utc))
        self.assertEqual(result["successful_feeds"], 1)
        self.assertEqual(result["items_seen"], 1)
        self.assertEqual(len(result["rejected_feeds"]), 1)

    def test_old_items_receive_no_freshness_bonus(self):
        item = {"title": "Small business support and training", "summary": "Employment jobs",
                "url": "https://agency.example/item", "published": "Mon, 01 Jan 2024 10:00:00 GMT"}
        result = classify_item(item, dt.datetime(2026, 12, 18, tzinfo=dt.timezone.utc))
        self.assertEqual(result["score"], 65)

    def test_parses_atom_feed(self):
        atom = b'''<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Saving and budgeting basics</title><link href="https://agency.example/saving"/><updated>2026-12-18T10:00:00Z</updated><summary>Personal finance guidance</summary></entry></feed>'''
        items = parse_feed(atom, "https://agency.example/atom.xml", "Agency")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["url"], "https://agency.example/saving")
        result = classify_item(items[0], dt.datetime(2026, 12, 18, 11, 0, tzinfo=dt.timezone.utc))
        self.assertEqual(result["published_at"], "2026-12-18T10:00:00+00:00")
        self.assertGreaterEqual(result["score"], 50)

    def test_skips_non_https_story_links(self):
        feed = b'''<rss><channel><item><title>Budgeting and savings</title><link>http://agency.example/story</link></item></channel></rss>'''
        self.assertEqual(parse_feed(feed, "https://agency.example/rss", "Agency"), [])

    def test_rejects_dtd_and_entity_declarations(self):
        payload = b'<!DOCTYPE rss [<!ENTITY x "expanded">]><rss><channel></channel></rss>'
        with self.assertRaises(ValueError):
            parse_feed(payload, "https://agency.example/feed", "Agency")

    def test_feed_urls_reject_credentials_and_nonstandard_ports(self):
        with self.assertRaises(ValueError):
            _validate_feed_url("https://user:pass@agency.example/feed", {"agency.example"})
        with self.assertRaises(ValueError):
            _validate_feed_url("https://agency.example:8443/feed", {"agency.example"})

    def test_redirect_handler_blocks_unapproved_destination_before_following(self):
        handler = _AllowlistedRedirectHandler({"agency.example"})
        request = __import__("urllib.request", fromlist=["Request"]).Request("https://agency.example/feed")
        with self.assertRaises(ValueError):
            handler.redirect_request(request, None, 302, "Found", {}, "https://127.0.0.1/admin")

    def test_scout_deduplicates_against_backlog_title(self):
        config = {"allowed_domains": ["agency.example"],
                  "feeds": [{"url": "https://agency.example/feed.xml", "publisher": "Agency"}]}
        with tempfile.TemporaryDirectory() as temp:
            db = Path(temp) / "topics.sqlite3"
            with connect(db) as conn:
                added, _ = add_topic(conn, "New small business training and jobs report",
                                     "How small firms can improve employee skills and hiring outcomes",
                                     "business-building")
                self.assertTrue(added)
            with patch("wealth_factory.scout._fetch_feed", return_value=RSS):
                result = scout(config, db, dt.datetime(2026, 12, 18, tzinfo=dt.timezone.utc))
            self.assertEqual(result["new_candidates"], 0)

if __name__ == "__main__":
    unittest.main()
