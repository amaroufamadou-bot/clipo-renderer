import sqlite3
import tempfile
import unittest
from pathlib import Path

from scripts.run_series import load_candidates, load_history, persist_plan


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

    def test_history_is_persistent_and_records_review_status_not_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "scout.sqlite3"
            with sqlite3.connect(db) as conn:
                plan = {"episodes": [{
                    "title": "Comprendre l'inflation",
                    "source_url": "https://example.com/inflation",
                    "planned_date": "2027-01-01",
                    "format": "SHORT",
                }]}
                persist_plan(conn, plan)
            with sqlite3.connect(db) as conn:
                self.assertEqual(load_history(conn), ["Comprendre l'inflation"])
                row = conn.execute(
                    "SELECT editorial_status FROM series_history"
                ).fetchone()
                self.assertEqual(row[0], "PLANNED_NOT_REVIEWED")

    def test_duplicate_plan_is_rejected_without_partial_history_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "scout.sqlite3"
            with sqlite3.connect(db) as conn:
                plan = {"episodes": [
                    {"title": "Sujet A", "source_url": "", "planned_date": "2027-01-01", "format": "SHORT"},
                    {"title": "Sujet A", "source_url": "", "planned_date": "2027-01-03", "format": "LONG"},
                ]}
                with self.assertRaises(ValueError):
                    persist_plan(conn, plan)
                count = conn.execute("SELECT COUNT(*) FROM series_history").fetchone()[0]
                self.assertEqual(count, 0)


if __name__ == "__main__":
    unittest.main()
