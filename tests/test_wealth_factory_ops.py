import json
import tempfile
import unittest
from pathlib import Path

from wealth_factory.ops import add_topic, analytics_summary, audit_assets, connect, list_queue, queue_release, release_gate


class WealthFactoryOpsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_topic_duplicate_detection(self):
        with connect(self.root / "topics.sqlite") as db:
            ok, _ = add_topic(db, "Five skills to earn money", "How beginners can build proof and find first clients", "income-skills")
            self.assertTrue(ok)
            ok, message = add_topic(db, "Five skills to earn money", "How beginners can build proof and find first clients", "income-skills")
            self.assertFalse(ok)
            self.assertIn("duplicate", message.lower())

    def test_topic_rejects_unknown_pillar(self):
        with connect(self.root / "topics.sqlite") as db:
            with self.assertRaises(ValueError):
                add_topic(db, "A useful long title", "A sufficiently detailed angle for the episode", "crypto-signals")

    def test_asset_audit_blocks_missing_commercial_rights(self):
        results = audit_assets([{"file": "a.mp3", "source_url": "https://x.test", "creator": "A", "license": "CC-BY-4.0", "commercial_use": False}])
        self.assertEqual(results[0]["status"], "BLOCKED")

    def test_asset_audit_requires_attribution_for_cc_by(self):
        results = audit_assets([{"file": "a.mp3", "source_url": "https://x.test", "creator": "A", "license": "CC-BY-4.0", "commercial_use": True}])
        self.assertIn("attribution", results[0]["reason"])

    def test_release_gate_requires_qa_human_review_and_metadata(self):
        video = self.root / "video.mp4"
        video.write_bytes(b"fake-video")
        qa = self.root / "qa.json"
        qa.write_text(json.dumps({"status": "PASS", "score": 90, "hard_fail": False}))
        review = self.root / "review.json"
        review.write_text(json.dumps({"approved": True, "reviewer": "owner", "reviewed_at": "2026-12-18T10:00:00Z"}))
        metadata = self.root / "metadata.json"
        metadata.write_text(json.dumps({"title": "Title", "description": "Description", "visibility": "private", "made_for_kids": False}))
        ok, errors = release_gate(video, qa, review, metadata)
        self.assertTrue(ok)
        self.assertEqual(errors, [])

    def test_release_gate_blocks_review_without_human_signoff(self):
        video = self.root / "video.mp4"
        video.write_bytes(b"fake-video")
        qa = self.root / "qa.json"
        qa.write_text(json.dumps({"status": "PASS", "score": 90}))
        review = self.root / "review.json"
        review.write_text("{}")
        metadata = self.root / "metadata.json"
        metadata.write_text(json.dumps({"title": "Title", "description": "Description", "visibility": "private", "made_for_kids": False}))
        ok, errors = release_gate(video, qa, review, metadata)
        self.assertFalse(ok)
        self.assertTrue(any("human reviewer" in e for e in errors))

    def test_analytics_summary(self):
        csv_file = self.root / "export.csv"
        csv_file.write_text("Video,Views,Likes,Comments\nA,100,10,2\nB,300,30,3\n")
        result = analytics_summary(csv_file)
        self.assertEqual(result["views"], 400)
        self.assertEqual(result["likes"], 40)
        self.assertEqual(result["like_rate"], 0.1)

    def test_queue_requires_release_gate_and_timezone(self):
        video = self.root / "video.mp4"
        video.write_bytes(b"fake-video")
        qa = self.root / "qa.json"
        qa.write_text(json.dumps({"status": "PASS", "score": 90, "hard_fail": False}))
        review = self.root / "review.json"
        review.write_text(json.dumps({"approved": True, "reviewer": "owner", "reviewed_at": "2026-12-18T10:00:00Z"}))
        metadata = self.root / "metadata.json"
        metadata.write_text(json.dumps({"title": "Title", "description": "Description", "visibility": "private", "made_for_kids": False}))
        with connect(self.root / "queue.sqlite") as db:
            ok, errors = queue_release(db, "episode-001", "youtube-shorts", "2026-12-20T09:00:00+01:00", video, qa, review, metadata)
            self.assertTrue(ok, errors)
            self.assertEqual(list_queue(db)[0]["status"], "READY_FOR_MANUAL_UPLOAD")
            duplicate, duplicate_errors = queue_release(db, "episode-001", "youtube-shorts", "2026-12-21T09:00:00+01:00", video, qa, review, metadata)
            self.assertFalse(duplicate)
            self.assertIn("already", duplicate_errors[0])

    def test_queue_rejects_timezone_free_schedule(self):
        video = self.root / "video.mp4"
        video.write_bytes(b"fake-video")
        qa = self.root / "qa.json"
        qa.write_text(json.dumps({"status": "PASS", "score": 90}))
        review = self.root / "review.json"
        review.write_text(json.dumps({"approved": True, "reviewer": "owner", "reviewed_at": "now"}))
        metadata = self.root / "metadata.json"
        metadata.write_text(json.dumps({"title": "Title", "description": "Description", "visibility": "private", "made_for_kids": False}))
        with connect(self.root / "queue.sqlite") as db:
            ok, errors = queue_release(db, "episode-002", "youtube-shorts", "2026-12-20T09:00:00", video, qa, review, metadata)
            self.assertFalse(ok)
            self.assertTrue(any("timezone" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
