#!/usr/bin/env python3
"""Build a review-first series calendar with persistent SQLite topic history."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from wealth_factory.series_planner import build_series_plan, render_markdown


def ensure_history(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS series_history (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            normalized_title TEXT NOT NULL UNIQUE,
            source_url TEXT NOT NULL DEFAULT '',
            planned_date TEXT NOT NULL,
            format TEXT NOT NULL,
            editorial_status TEXT NOT NULL DEFAULT 'PLANNED_NOT_REVIEWED',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()


def load_candidates(db_path: Path, limit: int = 100) -> list[dict]:
    if not db_path.is_file():
        raise FileNotFoundError(f"Scout database not found: {db_path}")
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "topic_candidates" not in tables:
            raise ValueError("Scout database has no topic_candidates table; run the Scout first.")
        rows = conn.execute(
            """SELECT title, summary, pillar, source_url, publisher, score
               FROM topic_candidates
               WHERE status = 'candidate'
               ORDER BY score DESC, discovered_at DESC
               LIMIT ?""",
            (limit,),
        ).fetchall()
    return [
        {"title": row["title"], "summary": row["summary"], "pillar": row["pillar"],
         "url": row["source_url"], "publisher": row["publisher"], "score": row["score"]}
        for row in rows
    ]


def load_history(conn: sqlite3.Connection) -> list[str]:
    ensure_history(conn)
    return [row[0] for row in conn.execute(
        "SELECT title FROM series_history ORDER BY id"
    ).fetchall()]


def persist_plan(conn: sqlite3.Connection, plan: dict) -> None:
    """Persist planned topics atomically; never mark an episode as published."""
    ensure_history(conn)
    try:
        with conn:
            for episode in plan["episodes"]:
                normalized = " ".join(episode["title"].casefold().split())
                conn.execute(
                    """INSERT INTO series_history
                       (title, normalized_title, source_url, planned_date, format, editorial_status)
                       VALUES (?, ?, ?, ?, ?, 'PLANNED_NOT_REVIEWED')""",
                    (episode["title"], normalized, episode.get("source_url", ""),
                     episode["planned_date"], episode["format"]),
                )
    except sqlite3.IntegrityError as exc:
        raise ValueError(
            "A topic from this plan is already in series history. Rebuild the plan using the updated history."
        ) from exc


def _ical_escape(value: str) -> str:
    return (str(value).replace("\\", "\\\\").replace("\r\n", "\n")
            .replace("\r", "\n").replace("\n", "\\n")
            .replace(",", "\\,").replace(";", "\\;"))


def _fold_ical_line(line: str, limit: int = 75) -> list[str]:
    """Fold an RFC 5545 content line without splitting a UTF-8 character."""
    parts: list[str] = []
    current = ""
    for char in line:
        candidate = current + char
        if current and len(candidate.encode("utf-8")) > limit:
            parts.append(current)
            current = " " + char
        else:
            current = candidate
    parts.append(current)
    return parts


def render_ical(plan: dict) -> str:
    """Export planned episodes as importable all-day calendar events."""
    episodes = plan.get("episodes")
    if not isinstance(episodes, list) or not episodes:
        raise ValueError("A calendar export requires at least one planned episode.")
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Wealth Factory//Review-first Series Planner//FR",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
    ]
    for episode in episodes:
        if not isinstance(episode, dict):
            raise ValueError("Calendar episode must be an object.")
        date = dt.date.fromisoformat(episode["planned_date"])
        next_date = date + dt.timedelta(days=1)
        title = str(episode["title"]).strip()
        episode_format = str(episode["format"]).upper()
        if not title or episode_format not in {"SHORT", "LONG"}:
            raise ValueError("Calendar episode requires a title and SHORT or LONG format.")
        fingerprint = " ".join(title.casefold().split())
        uid_hash = hashlib.sha256(
            f"{date.isoformat()}|{episode_format}|{fingerprint}".encode("utf-8")
        ).hexdigest()
        description = (
            f"Format : {episode_format}\n"
            f"Pilier : {episode.get('pillar', 'À classifier')}\n"
            "Statut : planifié, non relu\n"
            "Revue humaine requise. Non rendu et non publié."
        )
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{uid_hash}@wealthfactory.local",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{date.strftime('%Y%m%d')}",
            f"DTEND;VALUE=DATE:{next_date.strftime('%Y%m%d')}",
            f"SUMMARY:{_ical_escape(episode_format + ' — ' + title)}",
            f"DESCRIPTION:{_ical_escape(description)}",
            "STATUS:TENTATIVE",
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ])
    lines.append("END:VCALENDAR")
    return "\r\n".join(
        folded for line in lines for folded in _fold_ical_line(line)
    ) + "\r\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a dated Wealth Factory series plan from Scout candidates.")
    parser.add_argument("--db", type=Path, default=Path("data/wealth_factory.sqlite3"))
    parser.add_argument("--start-date", required=True, help="YYYY-MM-DD")
    parser.add_argument("--episodes", type=int, default=10)
    parser.add_argument("--cadence-days", type=int, default=2)
    parser.add_argument("--existing-titles", type=Path, help="Optional JSON array of additional previously covered titles.")
    parser.add_argument("--output-dir", type=Path, default=Path("out/series"))
    args = parser.parse_args()
    try:
        candidates = load_candidates(args.db)
        with sqlite3.connect(args.db) as conn:
            existing = load_history(conn)
        if args.existing_titles:
            extra = json.loads(args.existing_titles.read_text(encoding="utf-8"))
            if not isinstance(extra, list) or not all(isinstance(item, str) for item in extra):
                raise ValueError("--existing-titles must contain a JSON array of strings.")
            existing.extend(extra)
        plan = build_series_plan(
            candidates, args.start_date, args.episodes, args.cadence_days,
            existing_titles=existing,
        )
        args.output_dir.mkdir(parents=True, exist_ok=True)
        (args.output_dir / "series-plan.json").write_text(
            json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        (args.output_dir / "series-calendar.md").write_text(
            render_markdown(plan), encoding="utf-8"
        )
        (args.output_dir / "series-calendar.ics").write_text(
            render_ical(plan), encoding="utf-8"
        )
        with sqlite3.connect(args.db) as conn:
            persist_plan(conn, plan)
    except (OSError, ValueError, sqlite3.Error) as exc:
        raise SystemExit(f"Series planning failed: {exc}") from exc
    print(
        f"Created and recorded {plan['episode_count']} planned episodes. "
        "History prevents repeat topics; nothing was rendered or published."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
