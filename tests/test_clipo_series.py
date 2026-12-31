import tempfile
import unittest
from pathlib import Path

from scripts.clipo_series import plan_series, export_ical


class ClipoSeriesPlannerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "clipo.sqlite3"

    def tearDown(self):
        self.temp.cleanup()

    def test_plans_recurring_episodes_with_review_only_status(self):
        plan = plan_series(self.db, "Finance hebdo", "project-1",
                           ["Comprendre son budget", "Construire une épargne", "Éviter les frais inutiles"],
                           "2027-01-05", 3, "SHORT")
        self.assertEqual([x["planned_date"] for x in plan["episodes"]],
                         ["2027-01-05", "2027-01-08", "2027-01-11"])
        self.assertTrue(all(x["status"] == "PLANNED_NOT_REVIEWED" for x in plan["episodes"]))
        self.assertEqual(plan["publication_status"], "NOT_PUBLISHED")

    def test_duplicate_history_rejects_the_whole_new_plan(self):
        plan_series(self.db, "Série A", "project-1", ["Sujet A", "Sujet B", "Sujet C"], "2027-01-01")
        with self.assertRaisesRegex(ValueError, "no partial plan"):
            plan_series(self.db, "Série B", "project-1", ["Sujet D", "Sujet B", "Sujet E"], "2027-02-01")
        from scripts.clipo_series import connect
        conn = connect(self.db)
        count = conn.execute("SELECT COUNT(*) FROM clipo_episodes").fetchone()[0]
        conn.close()
        self.assertEqual(count, 3)

    def test_ical_export_escapes_text_and_marks_events_tentative(self):
        plan = plan_series(self.db, "Série", "project-2",
                           ["Analyse, marge; trésorerie", "Chapitre deux", "Chapitre trois"],
                           "2027-02-01", 7, "LONG")
        calendar = export_ical(plan)
        self.assertIn("BEGIN:VCALENDAR", calendar)
        self.assertIn("STATUS:TENTATIVE", calendar)
        self.assertIn("Non rendu et non publié", calendar)
        self.assertIn("Analyse\\, marge\\; trésorerie", calendar)
        self.assertNotIn("STATUS:CONFIRMED", calendar)

    def test_ical_lines_are_folded_at_utf8_safe_75_octets(self):
        title = "Économie et stratégie " * 8
        plan = plan_series(self.db, "Série", "project-3",
                           [title + " A", "Sujet B", "Sujet C"], "2027-03-01")
        calendar = export_ical(plan)
        for line in calendar.splitlines():
            self.assertLessEqual(len(line.encode("utf-8")), 75)

    def test_rejects_invalid_date_format_and_cadence(self):
        topics = ["A", "B", "C"]
        with self.assertRaises(ValueError):
            plan_series(self.db, "Série", "project", topics, "01-01-2027")
        with self.assertRaises(ValueError):
            plan_series(self.db, "Série", "project", topics, "2027-01-01", 0)

    def test_requires_at_least_three_unique_topics(self):
        with self.assertRaisesRegex(ValueError, "3–100"):
            plan_series(self.db, "Série", "project", ["Un", "Deux"], "2027-01-01")
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            plan_series(self.db, "Série", "project", ["Un", "un", "Deux"], "2027-01-01")


if __name__ == "__main__":
    unittest.main()
