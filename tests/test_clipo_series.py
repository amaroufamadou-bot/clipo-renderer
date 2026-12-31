import datetime as dt
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.clipo_series import (
    plan_series, export_ical, attach_episode_script, approve_episode_for_render, enqueue_render_job,
    claim_next_render_job, complete_render_job, fail_render_job, review_render_job,
)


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

    def _long_script(self):
        sentence = "Cette méthode aide à comprendre les décisions financières et à agir avec prudence."
        paragraph = " ".join([sentence] * 15)
        return "# Introduction\n" + paragraph + "\n# Méthode\n" + paragraph + "\n# Conclusion\n" + paragraph

    def _approved_episode(self):
        plan = plan_series(self.db, "Queue", "project-q",
                           ["Sujet un", "Sujet deux", "Sujet trois"], "2025-01-01", video_format="LONG")
        episode_id = plan["episodes"][0]["id"]
        attach_episode_script(self.db, "project-q", episode_id, self._long_script())
        approve_episode_for_render(self.db, "project-q", episode_id, "Éditrice")
        return episode_id

    def test_render_queue_requires_human_approval_and_is_idempotent(self):
        plan = plan_series(self.db, "Queue", "project-q",
                           ["Sujet un", "Sujet deux", "Sujet trois"], "2027-01-01", video_format="LONG")
        episode_id = plan["episodes"][0]["id"]
        attach_episode_script(self.db, "project-q", episode_id, self._long_script())
        with self.assertRaisesRegex(ValueError, "human must approve"):
            enqueue_render_job(self.db, "project-q", episode_id, "idem-key-0001")
        approve_episode_for_render(self.db, "project-q", episode_id, "Éditrice")
        first = enqueue_render_job(self.db, "project-q", episode_id, "idem-key-0001")
        second = enqueue_render_job(self.db, "project-q", episode_id, "idem-key-0001")
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(first["status"], "QUEUED")
        with self.assertRaisesRegex(ValueError, "already bound"):
            enqueue_render_job(self.db, "project-q", episode_id, "idem-key-0002")

    def test_future_series_episode_is_not_claimed_before_its_planned_date(self):
        plan = plan_series(self.db, "Future", "project-future",
                           ["Sujet un", "Sujet deux", "Sujet trois"], "2027-01-01", video_format="LONG")
        episode_id = plan["episodes"][0]["id"]
        attach_episode_script(self.db, "project-future", episode_id, self._long_script())
        approve_episode_for_render(self.db, "project-future", episode_id, "Éditrice")
        job = enqueue_render_job(self.db, "project-future", episode_id, "future-key-0001")
        before_due = dt.datetime(2026, 12, 31, 23, 59, tzinfo=dt.timezone.utc)
        self.assertIsNone(claim_next_render_job(self.db, "worker-early", now=before_due))
        due = dt.datetime(2027, 1, 1, 0, 0, tzinfo=dt.timezone.utc)
        claim = claim_next_render_job(self.db, "worker-due", now=due)
        self.assertEqual(claim["id"], job["id"])

    def test_render_queue_claim_retry_and_human_review_gate(self):
        episode_id = self._approved_episode()
        job = enqueue_render_job(self.db, "project-q", episode_id, "retry-key-0001", max_attempts=2)
        claim = claim_next_render_job(self.db, "worker-a", lease_seconds=60)
        self.assertEqual(claim["id"], job["id"])
        self.assertEqual(claim["attempts"], 1)
        failed = fail_render_job(self.db, "project-q", job["id"], claim["lease_token"], "temporary renderer error")
        self.assertEqual(failed["status"], "QUEUED")
        claim2 = claim_next_render_job(self.db, "worker-b", lease_seconds=60)
        self.assertEqual(claim2["attempts"], 2)
        done = complete_render_job(self.db, "project-q", job["id"], claim2["lease_token"], "artifacts/review.mp4")
        self.assertEqual(done["status"], "RENDERED_PENDING_REVIEW")
        approved = review_render_job(self.db, "project-q", job["id"], "Responsable", True)
        self.assertEqual(approved["status"], "APPROVED_PRIVATE")
        with self.assertRaisesRegex(ValueError, "Only a rendered artifact"):
            review_render_job(self.db, "project-q", job["id"], "Responsable", True)

    def test_worker_runs_approved_long_episode_and_stops_for_review(self):
        episode_id = self._approved_episode()
        job = enqueue_render_job(self.db, "project-q", episode_id, "worker-key-0001")
        with tempfile.TemporaryDirectory() as output:
            def fake_render(title, script_path, target, music, style, voice):
                (target / "clipo-longform.mp4").write_bytes(b"verified-mp4")
                return {"title": title, "duration_seconds": 240, "publication_status": "NOT_PUBLISHED"}
            with patch("scripts.clipo_longform.render", side_effect=fake_render):
                from scripts.clipo_series_worker import run_once
                result = run_once(self.db, "worker-test", Path(output))
            artifact_exists = Path(result["artifact_path"]).is_file()
        self.assertEqual(result["status"], "RENDERED_PENDING_REVIEW")
        self.assertEqual(result["publication_status"], "NOT_PUBLISHED")
        self.assertTrue(artifact_exists)
        self.assertEqual(result["job"]["status"], "RENDERED_PENDING_REVIEW")

    def test_worker_failure_is_requeued_with_bounded_attempts(self):
        episode_id = self._approved_episode()
        job = enqueue_render_job(self.db, "project-q", episode_id, "worker-fail-001", max_attempts=2)
        with tempfile.TemporaryDirectory() as output:
            with patch("scripts.clipo_longform.render", side_effect=RuntimeError("test renderer failure")):
                from scripts.clipo_series_worker import run_once
                result = run_once(self.db, "worker-test", Path(output))
        self.assertEqual(result["status"], "QUEUED")
        self.assertEqual(result["attempts"], 1)

    def test_render_queue_rejects_cross_project_claim_completion(self):
        episode_id = self._approved_episode()
        job = enqueue_render_job(self.db, "project-q", episode_id, "scope-key-0001")
        claim = claim_next_render_job(self.db, "worker-a")
        with self.assertRaisesRegex(ValueError, "invalid, expired or belongs"):
            complete_render_job(self.db, "other-project", job["id"], claim["lease_token"], "review.mp4")

    def test_expired_render_lease_is_reclaimed_with_new_token(self):
        episode_id = self._approved_episode()
        job = enqueue_render_job(self.db, "project-q", episode_id, "lease-key-0001", max_attempts=2)
        start = dt.datetime(2025, 1, 1, tzinfo=dt.timezone.utc)
        first = claim_next_render_job(self.db, "worker-a", lease_seconds=30, now=start)
        with self.assertRaisesRegex(ValueError, "lease has expired"):
            fail_render_job(self.db, "project-q", job["id"], first["lease_token"], "late failure")
        second = claim_next_render_job(self.db, "worker-b", lease_seconds=30,
                                       now=start + dt.timedelta(seconds=31))
        self.assertEqual(second["id"], job["id"])
        self.assertEqual(second["attempts"], 2)
        self.assertNotEqual(second["lease_token"], first["lease_token"])

    def test_render_queue_exhausts_bounded_retries(self):
        episode_id = self._approved_episode()
        job = enqueue_render_job(self.db, "project-q", episode_id, "exhaust-key-01", max_attempts=1)
        claim = claim_next_render_job(self.db, "worker-a")
        failed = fail_render_job(self.db, "project-q", job["id"], claim["lease_token"], "fatal render error")
        self.assertEqual(failed["status"], "FAILED")
        self.assertIsNone(claim_next_render_job(self.db, "worker-b"))

    def test_requires_at_least_three_unique_topics(self):
        with self.assertRaisesRegex(ValueError, "3–100"):
            plan_series(self.db, "Série", "project", ["Un", "Deux"], "2027-01-01")
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            plan_series(self.db, "Série", "project", ["Un", "un", "Deux"], "2027-01-01")


if __name__ == "__main__":
    unittest.main()
