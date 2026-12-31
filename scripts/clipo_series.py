#!/usr/bin/env python3
"""Review-first Clipo series planner with SQLite history and RFC 5545 calendar export."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sqlite3
import uuid
from pathlib import Path


def normalize_title(value: str) -> str:
    return " ".join(str(value).casefold().split())


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS clipo_series (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            name TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(project_id, name)
        );
        CREATE TABLE IF NOT EXISTS clipo_episodes (
            id TEXT PRIMARY KEY,
            series_id TEXT NOT NULL REFERENCES clipo_series(id) ON DELETE CASCADE,
            project_id TEXT NOT NULL,
            title TEXT NOT NULL,
            normalized_title TEXT NOT NULL,
            planned_date TEXT NOT NULL,
            format TEXT NOT NULL CHECK(format IN ('SHORT','LONG')),
            status TEXT NOT NULL DEFAULT 'PLANNED_NOT_REVIEWED',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(project_id, normalized_title)
        );
    """)
    conn.commit()
    return conn


def plan_series(db_path: Path, series_name: str, project_id: str, topics: list[str],
                start_date: str, cadence_days: int = 2, video_format: str = "SHORT") -> dict:
    name = str(series_name or "").strip()
    project = str(project_id or "").strip()
    cleaned = [str(x).strip() for x in topics if str(x).strip()]
    if not name or len(name) > 100 or not project or len(project) > 128:
        raise ValueError("A series name (1–100 chars) and project identifier are required.")
    if not 3 <= len(cleaned) <= 100:
        raise ValueError("A series plan requires 3–100 non-empty episode topics.")
    normalized = [normalize_title(x) for x in cleaned]
    if len(set(normalized)) != len(normalized):
        raise ValueError("Duplicate topics exist inside this series plan.")
    try:
        start = dt.date.fromisoformat(start_date)
    except (TypeError, ValueError) as exc:
        raise ValueError("Start date must use YYYY-MM-DD.") from exc
    if isinstance(cadence_days, bool) or not isinstance(cadence_days, int) or not 1 <= cadence_days <= 365:
        raise ValueError("Cadence must be an integer from 1 to 365 days.")
    fmt = str(video_format).upper()
    if fmt not in {"SHORT", "LONG"}:
        raise ValueError("Format must be SHORT or LONG.")

    conn = connect(db_path)
    try:
        with conn:
            existing = conn.execute(
                "SELECT id FROM clipo_series WHERE project_id=? AND name=?", (project, name)
            ).fetchone()
            series_id = existing["id"] if existing else str(uuid.uuid4())
            if not existing:
                conn.execute("INSERT INTO clipo_series(id,project_id,name) VALUES(?,?,?)",
                             (series_id, project, name))
            episodes = []
            for index, (title, key) in enumerate(zip(cleaned, normalized)):
                planned = start + dt.timedelta(days=index * cadence_days)
                episode_id = str(uuid.uuid4())
                conn.execute(
                    """INSERT INTO clipo_episodes
                       (id,series_id,project_id,title,normalized_title,planned_date,format,status)
                       VALUES(?,?,?,?,?,?,?,'PLANNED_NOT_REVIEWED')""",
                    (episode_id, series_id, project, title, key, planned.isoformat(), fmt),
                )
                episodes.append({"id": episode_id, "title": title, "planned_date": planned.isoformat(),
                                 "format": fmt, "status": "PLANNED_NOT_REVIEWED"})
        return {"series_id": series_id, "series_name": name, "project_id": project,
                "episodes": episodes, "review_required": True, "publication_status": "NOT_PUBLISHED"}
    except sqlite3.IntegrityError as exc:
        raise ValueError("A topic already exists in this project's series history; no partial plan was saved.") from exc
    finally:
        conn.close()


def ical_escape(value: str) -> str:
    return (str(value).replace("\\", "\\\\").replace("\r\n", "\n")
            .replace("\r", "\n").replace("\n", "\\n")
            .replace(",", "\\,").replace(";", "\\;"))


def fold_line(line: str, limit: int = 75) -> list[str]:
    parts: list[str] = []
    current = ""
    for char in line:
        if current and len((current + char).encode("utf-8")) > limit:
            parts.append(current)
            current = " " + char
        else:
            current += char
    parts.append(current)
    return parts


def export_ical(plan: dict) -> str:
    episodes = plan.get("episodes")
    if not isinstance(episodes, list) or not episodes:
        raise ValueError("Cannot export an empty Clipo series.")
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Clipo//Review-first Series Planner//FR",
             "CALSCALE:GREGORIAN", "METHOD:PUBLISH"]
    for episode in episodes:
        date = dt.date.fromisoformat(episode["planned_date"])
        title = str(episode["title"]).strip()
        fmt = str(episode["format"]).upper()
        if not title or fmt not in {"SHORT", "LONG"}:
            raise ValueError("Episode requires a title and SHORT or LONG format.")
        digest = hashlib.sha256((date.isoformat() + "|" + fmt + "|" + normalize_title(title)).encode("utf-8")).hexdigest()
        description = (f"Format : {fmt}\nStatut : planifié, non relu\n"
                       "Revue humaine requise. Non rendu et non publié.")
        lines.extend(["BEGIN:VEVENT", f"UID:{digest}@clipo.local", f"DTSTAMP:{now}",
                      f"DTSTART;VALUE=DATE:{date.strftime('%Y%m%d')}",
                      f"DTEND;VALUE=DATE:{(date + dt.timedelta(days=1)).strftime('%Y%m%d')}",
                      f"SUMMARY:{ical_escape('Clipo ' + fmt + ' — ' + title)}",
                      f"DESCRIPTION:{ical_escape(description)}", "STATUS:TENTATIVE",
                      "TRANSP:TRANSPARENT", "END:VEVENT"])
    lines.append("END:VCALENDAR")
    return "\r\n".join(folded for line in lines for folded in fold_line(line)) + "\r\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("clipo-series.sqlite3"))
    parser.add_argument("--series", required=True)
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--topics-file", type=Path, required=True,
                        help="UTF-8 file with one episode topic per line.")
    parser.add_argument("--start-date", required=True, help="YYYY-MM-DD")
    parser.add_argument("--cadence-days", type=int, default=2)
    parser.add_argument("--format", choices=("short", "long"), default="short")
    parser.add_argument("--ics-output", type=Path)
    args = parser.parse_args()
    topics = [line.strip() for line in args.topics_file.read_text(encoding="utf-8-sig").splitlines()
              if line.strip() and not line.lstrip().startswith("#")]
    plan = plan_series(args.db, args.series, args.project_id, topics, args.start_date,
                       args.cadence_days, args.format)
    if args.ics_output:
        args.ics_output.parent.mkdir(parents=True, exist_ok=True)
        args.ics_output.write_text(export_ical(plan), encoding="utf-8")
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    if args.ics_output:
        print("Calendar exported for review only: " + str(args.ics_output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
