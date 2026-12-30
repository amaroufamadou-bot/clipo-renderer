import sqlite3
import tempfile
import unittest
from pathlib import Path

from scripts.run_series import load_candidates


class ScoutSeriesIntegrationTests(unittest.TestCase):
    def test_loads_only_qualified_candidates_and_maps_source_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "scout.sqlite3"
            with sqlite3.connect(db) as conn:
                conn.execute("""CREATE TABLE topic_candidates (
                    id INTEGER PRIMARY KEY, title TEXT, summary TEXT, pillar TEXT,
                    source_url TEXT, publisher TEXT, published_at TEXT, score INTEGER,
                    status TEXT, fingerprint TEXT, discovered_at TEXT DEFAULT CURRENT_TIMESTAMP
                )""")
                conn.execute("""INSERT INTO topic_candidates
                    (title,summary,pillar,source_url,publisher,score,status,fingerprint)
                    VALUES (?,?,?,?,?,?,?,?)""",
                    ("Comprendre l'inflation", "Résumé", "financial-literacy",
                     "https://example.com/inflation", "Source", 70, "candidate", "comprendre inflation"))
                conn.execute("""INSERT INTO topic_candidates
                    (title,summary,pillar,source_url,publisher,score,status,fingerprint)
                    VALUES (?,?,?,?,?,?,?,?)""",
                    ("Sujet à revoir", "Résumé", "unknown", "https://example.com/review",
                     "Source", 20, "manual-review", "sujet revoir"))
            items = load_candidates(db)
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0]["url"], "https://example.com/inflation")
            self.assertEqual(items[0]["publisher"], "Source")
            self.assertEqual(items[0]["score"], 70)

    def test_missing_database_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                load_candidates(Path(tmp) / "missing.sqlite3")


if __name__ == "__main__":
    unittest.main()
