#!/usr/bin/env python3
"""Build a review-first series calendar from the Scout SQLite topic database."""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

from wealth_factory.series_planner import build_series_plan, render_markdown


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


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a dated Wealth Factory series plan from Scout candidates.")
    parser.add_argument("--db", type=Path, default=Path("data/wealth_factory.sqlite3"))
    parser.add_argument("--start-date", required=True, help="YYYY-MM-DD")
    parser.add_argument("--episodes", type=int, default=10)
    parser.add_argument("--cadence-days", type=int, default=2)
    parser.add_argument("--existing-titles", type=Path, help="Optional JSON array of previously covered titles.")
    parser.add_argument("--output-dir", type=Path, default=Path("out/series"))
    args = parser.parse_args()
    try:
        candidates = load_candidates(args.db)
        existing = json.loads(args.existing_titles.read_text(encoding="utf-8")) if args.existing_titles else []
        plan = build_series_plan(candidates, args.start_date, args.episodes, args.cadence_days,
                                 existing_titles=existing)
    except (OSError, ValueError, sqlite3.Error) as exc:
        raise SystemExit(f"Series planning failed: {exc}") from exc
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "series-plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (args.output_dir / "series-calendar.md").write_text(render_markdown(plan), encoding="utf-8")
    print(f"Created {plan['episode_count']} planned episodes from Scout candidates. Nothing was rendered or published.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
