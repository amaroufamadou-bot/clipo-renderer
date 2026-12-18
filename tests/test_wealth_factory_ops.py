import hashlib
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
        video_hash = hashlib.sha256(video.read_bytes()).hexdigest()
        qa.write_text(json.dumps({"status": "PASS", "score": 90, "hard_fail": False,
                                  "human_review_required": True, "video_sha256": video_hash}))
        review = self.root / "review.json"
        review.write_text(json.dumps({"approved": True, "reviewer": "owner", "reviewed_at": "2026-12-18T10:00:00Z",
                                      "video_sha256": video_hash}))
        metadata = self.root / "metadata.json"
        metadata.write_text(json.dumps({"title": "Title", "description": "Description", "visibility": "private", "made_for_kids": False}))
        ok, errors = release_gate(video, qa, review, metadata)
        self.assertTrue(ok)
        self.assertEqual(errors, [])

    def test_release_gate_blocks_review_without_human_signoff(self):
        video = self.root / "video.mp4"
        video.write_bytes(b"fake-video")
        qa = self.root / "qa.json"
        video_hash = hashlib.sha256(video.read_bytes()).hexdigest()
        qa.write_text(json.dumps({"status": "PASS", "score": 90,
                                  "human_review_required": True, "video_sha256": video_hash}))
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
        video_hash = hashlib.sha256(video.read_bytes()).hexdigest()
        qa.write_text(json.dumps({"status": "PASS", "score": 90, "hard_fail": False,
                                  "human_review_required": True, "video_sha256": video_hash}))
        review = self.root / "review.json"
        review.write_text(json.dumps({"approved": True, "reviewer": "owner",
                                      "reviewed_at": "2026-12-18T10:00:00Z",
                                      "video_sha256": video_hash}))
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
        video_hash = hashlib.sha256(video.read_bytes()).hexdigest()
        qa.write_text(json.dumps({"status": "PASS", "score": 90,
                                  "human_review_required": True, "video_sha256": video_hash}))
        review = self.root / "review.json"
        review.write_text(json.dumps({"approved": True, "reviewer": "owner", "reviewed_at": "now",
                                      "video_sha256": video_hash}))
        metadata = self.root / "metadata.json"
        metadata.write_text(json.dumps({"title": "Title", "description": "Description", "visibility": "private", "made_for_kids": False}))
        with connect(self.root / "queue.sqlite") as db:
            ok, errors = queue_release(db, "episode-002", "youtube-shorts", "2026-12-20T09:00:00", video, qa, review, metadata)
            self.assertFalse(ok)
            self.assertTrue(any("timezone" in error for error in errors))

    def test_asset_audit_checks_file_exists(self):
        manifest = [{
            "file": "approved.mp3", "source_url": "https://example.com/asset",
            "creator": "Creator", "license": "OWNED", "commercial_use": True
        }]
        results = audit_assets(manifest, self.root)
        self.assertEqual(results[0]["status"], "BLOCKED")
        (self.root / "approved.mp3").write_bytes(b"audio")
        results = audit_assets(manifest, self.root)
        self.assertEqual(results[0]["status"], "PASS")

    def test_asset_audit_rejects_non_https_source(self):
        manifest = [{
            "file": "approved.mp3", "source_url": "http://example.com/asset",
            "creator": "Creator", "license": "OWNED", "commercial_use": True
        }]
        (self.root / "approved.mp3").write_bytes(b"audio")
        results = audit_assets(manifest, self.root)
        self.assertEqual(results[0]["status"], "BLOCKED")
        self.assertIn("valid_https_source_url", results[0]["reason"])

    def test_release_gate_rejects_stale_qa_for_different_video(self):
        video = self.root / "video.mp4"
        video.write_bytes(b"first-video")
        qa = self.root / "qa.json"
        qa.write_text(json.dumps({"status": "PASS", "score": 95, "human_review_required": True,
                                  "video_sha256": hashlib.sha256(b"another-video").hexdigest()}))
        review = self.root / "review.json"
        review.write_text(json.dumps({"approved": True, "reviewer": "owner",
                                      "reviewed_at": "2026-12-18T10:00:00Z",
                                      "video_sha256": hashlib.sha256(video.read_bytes()).hexdigest()}))
        metadata = self.root / "metadata.json"
        metadata.write_text(json.dumps({"title": "Title", "description": "Description",
                                        "visibility": "private", "made_for_kids": False}))
        ok, errors = release_gate(video, qa, review, metadata)
        self.assertFalse(ok)
        self.assertTrue(any("SHA-256 mismatch" in error for error in errors))

    def test_release_gate_handles_json_arrays_without_crashing(self):
        video = self.root / "video.mp4"
        video.write_bytes(b"fake-video")
        qa = self.root / "qa.json"
        qa.write_text("[]")
        review = self.root / "review.json"
        review.write_text("[]")
        metadata = self.root / "metadata.json"
        metadata.write_text("[]")
        ok, errors = release_gate(video, qa, review, metadata)
        self.assertFalse(ok)
        self.assertGreaterEqual(len(errors), 3)

    def test_asset_audit_blocks_paths_outside_manifest_directory(self):
        outside = self.root.parent / "outside-asset.mp3"
        outside.write_bytes(b"asset")
        try:
            manifest = [{
                "file": "../outside-asset.mp3", "source_url": "https://example.com/asset",
                "creator": "Creator", "license": "OWNED", "commercial_use": True
            }]
            result = audit_assets(manifest, self.root)
            self.assertEqual(result[0]["status"], "BLOCKED")
            self.assertIn("asset_path_outside_manifest_directory", result[0]["reason"])
        finally:
            outside.unlink(missing_ok=True)

    def test_asset_audit_does_not_accept_string_false_as_commercial_permission(self):
        (self.root / "asset.mp3").write_bytes(b"asset")
        manifest = [{
            "file": "asset.mp3", "source_url": "https://example.com/asset",
            "creator": "Creator", "license": "OWNED", "commercial_use": "false"
        }]
        result = audit_assets(manifest, self.root)
        self.assertEqual(result[0]["status"], "BLOCKED")

    def test_asset_audit_blocks_malformed_license_type(self):
        (self.root / "asset.mp3").write_bytes(b"asset")
        manifest = [{
            "file": "asset.mp3", "source_url": "https://example.com/asset",
            "creator": "Creator", "license": ["OWNED"], "commercial_use": True
        }]
        result = audit_assets(manifest, self.root)
        self.assertEqual(result[0]["status"], "BLOCKED")

    def test_topic_add_rejects_non_https_source_url(self):
        with connect(self.root / "topics.sqlite") as db:
            with self.assertRaises(ValueError):
                add_topic(db, "A useful long title", "A sufficiently detailed angle for the episode",
                          "income-skills", "http://example.com/source")

    def test_topic_add_rejects_malformed_threshold_and_text(self):
        with connect(self.root / "topics.sqlite") as db:
            with self.assertRaises(ValueError):
                add_topic(db, "A useful long title", "A sufficiently detailed angle for the episode",
                          "income-skills", threshold=2)
            with self.assertRaises(ValueError):
                add_topic(db, ["A useful long title"], "A sufficiently detailed angle for the episode",
                          "income-skills")

if __name__ == "__main__":
    unittest.main()
