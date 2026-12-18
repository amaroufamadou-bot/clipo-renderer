from __future__ import annotations

import argparse
import csv
import difflib
import datetime as dt
import json
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path
from typing import Any

DEFAULT_DB = Path("data/wealth_factory.sqlite3")
VALID_PILLARS = {
    "personal-finance", "business-building", "income-skills",
    "entrepreneurship", "financial-literacy", "case-studies",
}


def normalize(value: str) -> str:
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS topics (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            angle TEXT NOT NULL,
            pillar TEXT NOT NULL,
            source_url TEXT,
            fingerprint TEXT NOT NULL UNIQUE,
            status TEXT NOT NULL DEFAULT 'planned',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS publish_queue (
            id INTEGER PRIMARY KEY,
            episode_id TEXT NOT NULL,
            platform TEXT NOT NULL,
            planned_at TEXT NOT NULL,
            video_path TEXT NOT NULL,
            metadata_path TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'READY_FOR_MANUAL_UPLOAD',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(episode_id, platform)
        )
    """)
    conn.commit()
    return conn


def add_topic(conn: sqlite3.Connection, title: str, angle: str, pillar: str,
              source_url: str | None = None, threshold: float = 0.84) -> tuple[bool, str]:
    if not isinstance(title, str) or not isinstance(angle, str):
        raise ValueError("Title and angle must be text.")
    if not isinstance(pillar, str) or pillar not in VALID_PILLARS:
        raise ValueError(f"Unknown pillar: {pillar}")
    if len(title.strip()) < 8 or len(angle.strip()) < 12:
        raise ValueError("Title must be at least 8 characters and angle at least 12.")
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not 0.5 <= threshold <= 1:
        raise ValueError("Duplicate threshold must be between 0.5 and 1.")
    if source_url is not None and not isinstance(source_url, str):
        raise ValueError("Topic source URL must be text.")
    if source_url:
        from urllib.parse import urlparse
        parsed = urlparse(source_url)
        try:
            valid_port = parsed.port in (None, 443)
        except ValueError:
            valid_port = False
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or not valid_port:
            raise ValueError("Topic source URL must be HTTPS on port 443 without embedded credentials.")
    fingerprint = normalize(title + " " + angle)
    if not fingerprint:
        raise ValueError("Title and angle must contain searchable letters or numbers.")
    rows = conn.execute("SELECT id,title,angle,fingerprint FROM topics").fetchall()
    for row in rows:
        ratio = difflib.SequenceMatcher(None, fingerprint, row["fingerprint"]).ratio()
        if ratio >= threshold:
            return False, f"Possible duplicate of topic #{row['id']}: {row['title']} (similarity {ratio:.0%})"
    try:
        conn.execute(
            "INSERT INTO topics(title,angle,pillar,source_url,fingerprint) VALUES(?,?,?,?,?)",
            (title.strip(), angle.strip(), pillar, source_url, fingerprint),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        return False, "Exact duplicate: topic already exists."
    return True, "Topic added to the editorial backlog."


def audit_assets(manifest: Any, base_dir: Path | None = None) -> list[dict[str, str]]:
    if not isinstance(manifest, list):
        raise ValueError("Asset manifest must be a JSON array.")
    results = []
    for index, asset in enumerate(manifest, 1):
        if not isinstance(asset, dict):
            results.append({"index": str(index), "status": "BLOCKED", "reason": "Asset entry is not an object"})
            continue
        missing = [key for key in ("file", "source_url", "creator", "license") if not str(asset.get(key, "")).strip()]
        file_value = str(asset.get("file", "")).strip()
        if file_value:
            asset_path = Path(file_value)
            if base_dir is not None:
                base = base_dir.resolve()
                asset_path = (asset_path if asset_path.is_absolute() else base / asset_path).resolve()
                if base not in asset_path.parents:
                    missing.append("asset_path_outside_manifest_directory")
                elif not asset_path.is_file():
                    missing.append("existing_asset_file")
            elif not asset_path.is_file():
                missing.append("existing_asset_file")
        source_url = str(asset.get("source_url", "")).strip()
        if source_url:
            from urllib.parse import urlparse
            parsed = urlparse(source_url)
            try:
                valid_port = parsed.port in (None, 443)
            except ValueError:
                valid_port = False
            if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or not valid_port:
                missing.append("valid_https_source_url")
        if asset.get("commercial_use") is not True:
            missing.append("commercial_use=true")
        license_name = asset.get("license")
        if not isinstance(license_name, str) or license_name not in {"CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "PUBLIC-DOMAIN", "OWNED"}:
            missing.append("approved_license")
        if isinstance(license_name, str) and license_name in {"CC-BY-4.0", "CC-BY-SA-4.0"} and not str(asset.get("attribution", "")).strip():
            missing.append("attribution")
        results.append({
            "index": str(index),
            "file": str(asset.get("file", "")),
            "status": "PASS" if not missing else "BLOCKED",
            "reason": "Rights metadata complete" if not missing else "Missing/invalid: " + ", ".join(missing),
        })
    return results


def _sha256(path: Path) -> str:
    import hashlib
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _aware_iso_datetime(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        parsed = dt.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        return parsed.tzinfo is not None and parsed.utcoffset() is not None
    except (TypeError, ValueError, OverflowError):
        return False


def release_gate(video: Path, qa_path: Path, human_review_path: Path,
                 metadata_path: Path, minimum_score: int = 78) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if isinstance(minimum_score, bool) or not isinstance(minimum_score, int) or not 0 <= minimum_score <= 100:
        return False, ["Minimum QA score must be an integer between 0 and 100."]
    if not video.is_file() or video.stat().st_size == 0:
        errors.append("Rendered MP4 is missing or empty.")
    else:
        video_hash = _sha256(video)

    try:
        qa = json.loads(qa_path.read_text(encoding="utf-8"))
        if not isinstance(qa, dict):
            raise ValueError("QA report must be a JSON object.")
        if qa.get("status") != "PASS":
            errors.append("Automated QA status must be PASS.")
        score = qa.get("score")
        if isinstance(score, bool) or not isinstance(score, (int, float)) or not minimum_score <= score <= 100:
            errors.append(f"QA score must be a number between {minimum_score} and 100.")
        if qa.get("hard_fail", False) is not False:
            errors.append("QA report contains a hard failure.")
        if qa.get("human_review_required") is not True:
            errors.append("QA report must explicitly retain the human-review requirement.")
        if video.is_file() and qa.get("video_sha256") != video_hash:
            errors.append("QA report does not match the current MP4 (SHA-256 mismatch). Re-run QA.")
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        errors.append("QA report is missing, invalid, or has an unsupported structure.")

    try:
        review = json.loads(human_review_path.read_text(encoding="utf-8"))
        if not isinstance(review, dict):
            raise ValueError("Human review must be a JSON object.")
        if review.get("approved") is not True or not isinstance(review.get("reviewer"), str) or not review["reviewer"].strip():
            errors.append("A named human reviewer must explicitly approve the complete video.")
        if not _aware_iso_datetime(review.get("reviewed_at")):
            errors.append("Human review timestamp must be ISO-8601 with an explicit timezone.")
        if video.is_file() and review.get("video_sha256") != video_hash:
            errors.append("Human review record does not match the current MP4 (SHA-256 mismatch).")
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        errors.append("Human review record is missing, invalid, or has an unsupported structure.")

    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if not isinstance(metadata, dict):
            raise ValueError("Metadata must be a JSON object.")
        for key in ("title", "description"):
            if not isinstance(metadata.get(key), str) or not metadata[key].strip():
                errors.append(f"Publication metadata field '{key}' is required.")
        if metadata.get("visibility") not in {"public", "unlisted", "private"}:
            errors.append("Visibility must be explicitly public, unlisted, or private.")
        if not isinstance(metadata.get("made_for_kids"), bool):
            errors.append("made_for_kids must be an explicit boolean.")
        thumbnail = metadata.get("thumbnail")
        if thumbnail:
            thumb_path = Path(thumbnail)
            if not thumb_path.is_absolute():
                thumb_path = metadata_path.resolve().parent / thumb_path
            if not thumb_path.is_file():
                errors.append("Configured thumbnail file does not exist.")
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        errors.append("Publication metadata file is missing, invalid, or has an unsupported structure.")
    return not errors, errors


def queue_release(conn: sqlite3.Connection, episode_id: str, platform: str, planned_at: str,
                  video: Path, qa: Path, human_review: Path, metadata: Path,
                  minimum_score: int = 78) -> tuple[bool, list[str]]:
    allowed = {"youtube-shorts", "tiktok", "instagram-reels", "facebook-reels", "linkedin"}
    errors: list[str] = []
    if not isinstance(platform, str) or platform not in allowed:
        errors.append("Unsupported platform identifier.")
    if not isinstance(episode_id, str) or not episode_id.strip():
        errors.append("episode_id must be a non-empty string.")
    if isinstance(minimum_score, bool) or not isinstance(minimum_score, int) or not 0 <= minimum_score <= 100:
        errors.append("Minimum QA score must be an integer between 0 and 100.")
    if not isinstance(planned_at, str) or not planned_at.strip():
        errors.append("planned_at must be a valid ISO-8601 datetime.")
    else:
        try:
            when = dt.datetime.fromisoformat(planned_at.replace("Z", "+00:00"))
            if when.tzinfo is None or when.utcoffset() is None:
                errors.append("planned_at must include an explicit timezone.")
        except ValueError:
            errors.append("planned_at must be a valid ISO-8601 datetime.")
    ready, gate_errors = release_gate(video, qa, human_review, metadata, minimum_score)
    errors.extend(gate_errors)
    if errors or not ready:
        return False, errors
    try:
        conn.execute(
            "INSERT INTO publish_queue(episode_id,platform,planned_at,video_path,metadata_path) VALUES(?,?,?,?,?)",
            (episode_id.strip(), platform, planned_at, str(video), str(metadata)),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        return False, ["This episode already has a queue entry for that platform."]
    return True, []


def list_queue(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [dict(row) for row in conn.execute(
        "SELECT id,episode_id,platform,planned_at,status,video_path FROM publish_queue ORDER BY planned_at"
    ).fetchall()]


def analytics_summary(csv_path: Path) -> dict[str, Any]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
        fields = {name.lower().strip(): name for name in (reader.fieldnames or [])}
    def column(*names: str) -> str | None:
        return next((fields[n] for n in names if n in fields), None)
    views_col = column("views", "video views")
    likes_col = column("likes")
    comments_col = column("comments")
    if not views_col:
        raise ValueError("CSV must contain a 'Views' column (YouTube Studio export).")
    def total(col: str | None) -> int:
        return sum(int(float((row.get(col) or "0").replace(",", ""))) for row in rows) if col else 0
    views, likes, comments = total(views_col), total(likes_col), total(comments_col)
    return {
        "videos": len(rows),
        "views": views,
        "likes": likes,
        "comments": comments,
        "like_rate": round(likes / views, 4) if views else 0,
        "comment_rate": round(comments / views, 4) if views else 0,
        "source_file": csv_path.name,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Wealth Factory local-first operations")
    sub = parser.add_subparsers(dest="command", required=True)
    topic = sub.add_parser("topic-add", help="Add an editorial idea with duplicate detection")
    topic.add_argument("--db", type=Path, default=DEFAULT_DB)
    topic.add_argument("--title", required=True)
    topic.add_argument("--angle", required=True)
    topic.add_argument("--pillar", required=True, choices=sorted(VALID_PILLARS))
    topic.add_argument("--source-url")
    assets = sub.add_parser("asset-audit", help="Audit asset rights metadata")
    assets.add_argument("manifest", type=Path)
    release = sub.add_parser("release-check", help="Check all gates; never uploads")
    release.add_argument("--video", type=Path, required=True)
    release.add_argument("--qa", type=Path, required=True)
    release.add_argument("--human-review", type=Path, required=True)
    release.add_argument("--metadata", type=Path, required=True)
    release.add_argument("--minimum-score", type=int, default=78)
    queue_add = sub.add_parser("queue-add", help="Queue a fully approved release for manual upload")
    queue_add.add_argument("--db", type=Path, default=DEFAULT_DB)
    queue_add.add_argument("--episode-id", required=True)
    queue_add.add_argument("--platform", required=True)
    queue_add.add_argument("--planned-at", required=True, help="ISO-8601 datetime with timezone")
    queue_add.add_argument("--video", type=Path, required=True)
    queue_add.add_argument("--qa", type=Path, required=True)
    queue_add.add_argument("--human-review", type=Path, required=True)
    queue_add.add_argument("--metadata", type=Path, required=True)
    queue = sub.add_parser("queue-list", help="List items awaiting manual platform upload")
    queue.add_argument("--db", type=Path, default=DEFAULT_DB)
    analytics = sub.add_parser("analytics", help="Summarize a YouTube Studio CSV export")
    analytics.add_argument("csv_file", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "topic-add":
            with connect(args.db) as conn:
                ok, message = add_topic(conn, args.title, args.angle, args.pillar, args.source_url)
            print(message)
            return 0 if ok else 2
        if args.command == "asset-audit":
            results = audit_assets(json.loads(args.manifest.read_text(encoding="utf-8")), args.manifest.resolve().parent)
            print(json.dumps(results, indent=2))
            return 0 if all(x["status"] == "PASS" for x in results) else 2
        if args.command == "release-check":
            ok, errors = release_gate(args.video, args.qa, args.human_review, args.metadata, args.minimum_score)
            print("READY FOR MANUAL UPLOAD" if ok else "RELEASE BLOCKED")
            for error in errors:
                print(f"- {error}")
            return 0 if ok else 2
        if args.command == "queue-add":
            with connect(args.db) as conn:
                ok, errors = queue_release(conn, args.episode_id, args.platform, args.planned_at,
                                           args.video, args.qa, args.human_review, args.metadata)
            if ok:
                print("Queued for manual upload only; no platform action was performed.")
                return 0
            print("QUEUE BLOCKED")
            for error in errors:
                print(f"- {error}")
            return 2
        if args.command == "queue-list":
            with connect(args.db) as conn:
                print(json.dumps(list_queue(conn), indent=2))
            return 0
        if args.command == "analytics":
            print(json.dumps(analytics_summary(args.csv_file), indent=2))
            return 0
    except (OSError, ValueError, sqlite3.Error) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
