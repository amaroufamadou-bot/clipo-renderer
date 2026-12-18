import json
from pathlib import Path

import pytest

from wealth_factory.ops import add_topic, analytics_summary, audit_assets, connect, release_gate


def test_topic_duplicate_detection(tmp_path):
    with connect(tmp_path / "topics.sqlite") as db:
        ok, _ = add_topic(db, "Five skills to earn money", "How beginners can build proof and find first clients", "income-skills")
        assert ok
        ok, message = add_topic(db, "Five skills to earn money", "How beginners can build proof and find first clients", "income-skills")
        assert not ok
        assert "duplicate" in message.lower()


def test_topic_rejects_unknown_pillar(tmp_path):
    with connect(tmp_path / "topics.sqlite") as db:
        with pytest.raises(ValueError):
            add_topic(db, "A useful long title", "A sufficiently detailed angle for the episode", "crypto-signals")


def test_asset_audit_blocks_missing_commercial_rights():
    results = audit_assets([{"file": "a.mp3", "source_url": "https://x.test", "creator": "A", "license": "CC-BY-4.0", "commercial_use": False}])
    assert results[0]["status"] == "BLOCKED"


def test_asset_audit_requires_attribution_for_cc_by():
    results = audit_assets([{"file": "a.mp3", "source_url": "https://x.test", "creator": "A", "license": "CC-BY-4.0", "commercial_use": True}])
    assert "attribution" in results[0]["reason"]


def test_release_gate_requires_qa_human_review_and_metadata(tmp_path):
    video = tmp_path / "video.mp4"
    video.write_bytes(b"fake-video")
    qa = tmp_path / "qa.json"
    qa.write_text(json.dumps({"status": "PASS", "score": 90, "hard_fail": False}))
    review = tmp_path / "review.json"
    review.write_text(json.dumps({"approved": True, "reviewer": "owner", "reviewed_at": "2026-12-18T10:00:00Z"}))
    metadata = tmp_path / "metadata.json"
    metadata.write_text(json.dumps({"title": "Title", "description": "Description", "visibility": "private", "made_for_kids": False}))
    ok, errors = release_gate(video, qa, review, metadata)
    assert ok
    assert errors == []


def test_release_gate_blocks_review_without_human_signoff(tmp_path):
    video = tmp_path / "video.mp4"
    video.write_bytes(b"fake-video")
    qa = tmp_path / "qa.json"
    qa.write_text(json.dumps({"status": "PASS", "score": 90}))
    review = tmp_path / "review.json"
    review.write_text("{}")
    metadata = tmp_path / "metadata.json"
    metadata.write_text(json.dumps({"title": "Title", "description": "Description", "visibility": "private", "made_for_kids": False}))
    ok, errors = release_gate(video, qa, review, metadata)
    assert not ok
    assert any("human reviewer" in e for e in errors)


def test_analytics_summary(tmp_path):
    csv_file = tmp_path / "export.csv"
    csv_file.write_text("Video,Views,Likes,Comments\nA,100,10,2\nB,300,30,3\n")
    result = analytics_summary(csv_file)
    assert result["views"] == 400
    assert result["likes"] == 40
    assert result["like_rate"] == 0.1
