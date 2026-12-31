#!/usr/bin/env python3
"""Review-first Clipo series planner with SQLite history and RFC 5545 calendar export."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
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
            review_status TEXT NOT NULL DEFAULT 'PENDING',
            reviewed_by TEXT,
            reviewed_at TEXT,
            script_text TEXT,
            script_sha256 TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(project_id, normalized_title)
        );
        CREATE TABLE IF NOT EXISTS clipo_render_jobs (
            id TEXT PRIMARY KEY,
            episode_id TEXT NOT NULL UNIQUE REFERENCES clipo_episodes(id) ON DELETE CASCADE,
            project_id TEXT NOT NULL,
            idempotency_key TEXT NOT NULL UNIQUE,
            status TEXT NOT NULL CHECK(status IN ('QUEUED','CLAIMED','RENDERED_PENDING_REVIEW','APPROVED_PRIVATE','NEEDS_REVISION','FAILED')),
            attempts INTEGER NOT NULL DEFAULT 0,
            max_attempts INTEGER NOT NULL DEFAULT 3,
            worker_id TEXT,
            lease_token TEXT,
            lease_expires_at TEXT,
            artifact_path TEXT,
            last_error TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
    """)
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(clipo_episodes)")}
    for name, declaration in (
        ("review_status", "TEXT NOT NULL DEFAULT 'PENDING'"),
        ("reviewed_by", "TEXT"),
        ("reviewed_at", "TEXT"),
        ("script_text", "TEXT"),
        ("script_sha256", "TEXT"),
    ):
        if name not in columns:
            conn.execute(f"ALTER TABLE clipo_episodes ADD COLUMN {name} {declaration}")
    conn.commit()
    return conn


def attach_episode_script(db_path: Path, project_id: str, episode_id: str, script_text: str) -> dict:
    project = str(project_id or "").strip()
    episode = str(episode_id or "").strip()
    script = str(script_text or "").strip()
    if not project or not episode or not script or len(script.encode("utf-8")) > 60000:
        raise ValueError("Project, episode and a non-empty script of at most 60 KB are required.")
    conn = connect(db_path)
    try:
        with conn:
            row = conn.execute(
                "SELECT format FROM clipo_episodes WHERE id=? AND project_id=?",
                (episode, project),
            ).fetchone()
            if not row:
                raise ValueError("Episode not found in this project.")
            if row["format"] != "LONG":
                raise ValueError("The durable series worker currently supports LONG episodes only.")
            from scripts.clipo_longform import parse_chapters
            chapters = parse_chapters(script)
            words = sum(len(re.findall(r"\b[\wÀ-ÿ'-]+\b", chapter["text"])) for chapter in chapters)
            digest = hashlib.sha256(script.encode("utf-8")).hexdigest()
            conn.execute(
                """UPDATE clipo_episodes SET script_text=?,script_sha256=?,review_status='PENDING',
                   reviewed_by=NULL,reviewed_at=NULL WHERE id=? AND project_id=?""",
                (script, digest, episode, project),
            )
        return {"episode_id": episode, "project_id": project, "format": "LONG",
                "word_count": words, "script_sha256": digest, "review_status": "PENDING"}
    finally:
        conn.close()


def approve_episode_for_render(db_path: Path, project_id: str, episode_id: str, reviewer: str) -> dict:
    project = str(project_id or "").strip()
    episode = str(episode_id or "").strip()
    reviewer = str(reviewer or "").strip()
    if not project or not episode or not reviewer or len(reviewer) > 120:
        raise ValueError("Project, episode and named human reviewer are required.")
    reviewed_at = dt.datetime.now(dt.timezone.utc).isoformat()
    conn = connect(db_path)
    try:
        with conn:
            row = conn.execute(
                "SELECT id,project_id,review_status,format,script_text FROM clipo_episodes WHERE id=? AND project_id=?",
                (episode, project),
            ).fetchone()
            if not row:
                raise ValueError("Episode not found in this project.")
            if row["format"] != "LONG" or not row["script_text"]:
                raise ValueError("Attach a validated 450–1500 word LONG script before human approval.")
            conn.execute(
                "UPDATE clipo_episodes SET review_status='APPROVED_FOR_RENDER',reviewed_by=?,reviewed_at=? WHERE id=? AND project_id=?",
                (reviewer, reviewed_at, episode, project),
            )
        return {"episode_id": episode, "project_id": project, "review_status": "APPROVED_FOR_RENDER",
                "reviewed_by": reviewer, "reviewed_at": reviewed_at}
    finally:
        conn.close()


def enqueue_render_job(db_path: Path, project_id: str, episode_id: str, idempotency_key: str,
                       max_attempts: int = 3) -> dict:
    project = str(project_id or "").strip()
    episode = str(episode_id or "").strip()
    key = str(idempotency_key or "").strip()
    if not project or not episode or not 8 <= len(key) <= 128:
        raise ValueError("Project, episode and an 8–128 character idempotency key are required.")
    if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or not 1 <= max_attempts <= 5:
        raise ValueError("max_attempts must be an integer from 1 to 5.")
    conn = connect(db_path)
    try:
        with conn:
            approved = conn.execute(
                "SELECT id FROM clipo_episodes WHERE id=? AND project_id=? AND format='LONG' AND script_text IS NOT NULL AND review_status='APPROVED_FOR_RENDER'",
                (episode, project),
            ).fetchone()
            if not approved:
                raise ValueError("A named human must approve this episode before it can enter the render queue.")
            existing = conn.execute(
                "SELECT * FROM clipo_render_jobs WHERE episode_id=? OR idempotency_key=?",
                (episode, key),
            ).fetchone()
            if existing:
                if existing["episode_id"] != episode or existing["project_id"] != project or existing["idempotency_key"] != key:
                    raise ValueError("Idempotency key or episode is already bound to another render job.")
                return dict(existing)
            job_id = str(uuid.uuid4())
            conn.execute(
                """INSERT INTO clipo_render_jobs
                   (id,episode_id,project_id,idempotency_key,status,max_attempts)
                   VALUES(?,?,?,?, 'QUEUED', ?)""",
                (job_id, episode, project, key, max_attempts),
            )
            row = conn.execute("SELECT * FROM clipo_render_jobs WHERE id=?", (job_id,)).fetchone()
            return dict(row)
    finally:
        conn.close()


def get_render_job_context(db_path: Path, project_id: str, job_id: str) -> dict:
    conn = connect(db_path)
    try:
        row = conn.execute(
            """SELECT j.id AS job_id,j.project_id,j.status,j.attempts,j.max_attempts,
                      e.id AS episode_id,e.title,e.format,e.planned_date,e.script_text,e.script_sha256
               FROM clipo_render_jobs j JOIN clipo_episodes e ON e.id=j.episode_id
               WHERE j.id=? AND j.project_id=?""",
            (str(job_id), str(project_id)),
        ).fetchone()
        if not row:
            raise ValueError("Render job not found in this project.")
        return dict(row)
    finally:
        conn.close()


def claim_next_render_job(db_path: Path, worker_id: str, lease_seconds: int = 900,
                          now: dt.datetime | None = None) -> dict | None:
    worker = str(worker_id or "").strip()
    if not worker or len(worker) > 120:
        raise ValueError("A named render worker is required.")
    if isinstance(lease_seconds, bool) or not isinstance(lease_seconds, int) or not 30 <= lease_seconds <= 3600:
        raise ValueError("Lease duration must be between 30 and 3600 seconds.")
    instant = now or dt.datetime.now(dt.timezone.utc)
    if instant.tzinfo is None:
        raise ValueError("Queue clock must be timezone-aware.")
    now_text = instant.astimezone(dt.timezone.utc).isoformat()
    expiry = (instant.astimezone(dt.timezone.utc) + dt.timedelta(seconds=lease_seconds)).isoformat()
    conn = connect(db_path)
    try:
        with conn:
            # Acquire the SQLite write lock before selecting so concurrent workers
            # cannot both observe and claim the same queued row.
            conn.execute("BEGIN IMMEDIATE")
            expired = conn.execute(
                "SELECT id,attempts,max_attempts FROM clipo_render_jobs WHERE status='CLAIMED' AND lease_expires_at<=?",
                (now_text,),
            ).fetchall()
            for row in expired:
                status = "QUEUED" if row["attempts"] < row["max_attempts"] else "FAILED"
                conn.execute(
                    "UPDATE clipo_render_jobs SET status=?,worker_id=NULL,lease_token=NULL,lease_expires_at=NULL,updated_at=? WHERE id=?",
                    (status, now_text, row["id"]),
                )
            row = conn.execute(
                """SELECT j.id FROM clipo_render_jobs j
                   JOIN clipo_episodes e ON e.id=j.episode_id AND e.project_id=j.project_id
                   WHERE j.status='QUEUED' AND j.attempts<j.max_attempts AND e.planned_date<=?
                   ORDER BY e.planned_date,j.created_at,j.id LIMIT 1""",
                (instant.astimezone(dt.timezone.utc).date().isoformat(),),
            ).fetchone()
            if not row:
                return None
            token = str(uuid.uuid4())
            conn.execute(
                """UPDATE clipo_render_jobs SET status='CLAIMED',attempts=attempts+1,worker_id=?,
                   lease_token=?,lease_expires_at=?,updated_at=? WHERE id=? AND status='QUEUED'""",
                (worker, token, expiry, now_text, row["id"]),
            )
            claimed = conn.execute("SELECT * FROM clipo_render_jobs WHERE id=?", (row["id"],)).fetchone()
            return dict(claimed)
    finally:
        conn.close()


def _owned_claim(conn: sqlite3.Connection, project_id: str, job_id: str, lease_token: str):
    row = conn.execute(
        "SELECT * FROM clipo_render_jobs WHERE id=? AND project_id=? AND status='CLAIMED' AND lease_token=?",
        (str(job_id), str(project_id), str(lease_token)),
    ).fetchone()
    if not row:
        raise ValueError("Render job claim is invalid, expired or belongs to another project.")
    return row


def complete_render_job(db_path: Path, project_id: str, job_id: str, lease_token: str,
                        artifact_path: str) -> dict:
    artifact = str(artifact_path or "").strip()
    if not artifact or len(artifact) > 1000 or any(ord(char) < 32 for char in artifact):
        raise ValueError("A valid artifact path or URI is required.")
    now_text = dt.datetime.now(dt.timezone.utc).isoformat()
    conn = connect(db_path)
    try:
        with conn:
            row = _owned_claim(conn, project_id, job_id, lease_token)
            if row["lease_expires_at"] and row["lease_expires_at"] <= now_text:
                raise ValueError("Render job lease has expired.")
            conn.execute(
                """UPDATE clipo_render_jobs SET status='RENDERED_PENDING_REVIEW',artifact_path=?,
                   worker_id=NULL,lease_token=NULL,lease_expires_at=NULL,updated_at=? WHERE id=?""",
                (artifact, now_text, job_id),
            )
            result = conn.execute("SELECT * FROM clipo_render_jobs WHERE id=?", (job_id,)).fetchone()
            return dict(result)
    finally:
        conn.close()


def fail_render_job(db_path: Path, project_id: str, job_id: str, lease_token: str, error: str) -> dict:
    message = str(error or "Unknown render error").strip()[:1000]
    now_text = dt.datetime.now(dt.timezone.utc).isoformat()
    conn = connect(db_path)
    try:
        with conn:
            row = _owned_claim(conn, project_id, job_id, lease_token)
            if row["lease_expires_at"] and row["lease_expires_at"] <= now_text:
                raise ValueError("Render job lease has expired.")
            status = "QUEUED" if row["attempts"] < row["max_attempts"] else "FAILED"
            conn.execute(
                """UPDATE clipo_render_jobs SET status=?,last_error=?,worker_id=NULL,lease_token=NULL,
                   lease_expires_at=NULL,updated_at=? WHERE id=?""",
                (status, message, now_text, job_id),
            )
            result = conn.execute("SELECT * FROM clipo_render_jobs WHERE id=?", (job_id,)).fetchone()
            return dict(result)
    finally:
        conn.close()


def review_render_job(db_path: Path, project_id: str, job_id: str, reviewer: str, approve: bool) -> dict:
    name = str(reviewer or "").strip()
    if not name or len(name) > 120 or not isinstance(approve, bool):
        raise ValueError("A named human reviewer and an explicit approval decision are required.")
    status = "APPROVED_PRIVATE" if approve else "NEEDS_REVISION"
    now_text = dt.datetime.now(dt.timezone.utc).isoformat()
    conn = connect(db_path)
    try:
        with conn:
            row = conn.execute(
                "SELECT id FROM clipo_render_jobs WHERE id=? AND project_id=? AND status='RENDERED_PENDING_REVIEW'",
                (str(job_id), str(project_id)),
            ).fetchone()
            if not row:
                raise ValueError("Only a rendered artifact in this project can be reviewed.")
            conn.execute(
                "UPDATE clipo_render_jobs SET status=?,last_error=?,updated_at=? WHERE id=?",
                (status, ("Approved by " if approve else "Revision requested by ") + name, now_text, job_id),
            )
            result = conn.execute("SELECT * FROM clipo_render_jobs WHERE id=?", (job_id,)).fetchone()
            return dict(result)
    finally:
        conn.close()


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
