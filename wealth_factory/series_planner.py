"""Review-first series calendar planner for Wealth Factory.

This plans an editorial sequence from already discovered candidates. It never
renders, uploads, schedules on a platform, or publishes videos.
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any


FORMATS = ("SHORT", "LONG")


def _normalise(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(char for char in value if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def _validate_date(value: str) -> dt.date:
    try:
        return dt.date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("start_date must use YYYY-MM-DD format") from exc


def _candidate_score(item: dict[str, Any]) -> float:
    score = item.get("score", 0)
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        return 0.0
    return float(score)


def build_series_plan(
    candidates: list[dict[str, Any]],
    start_date: str,
    episode_count: int | None = None,
    cadence_days: int = 3,
    formats: tuple[str, ...] = FORMATS,
    existing_titles: list[str] | None = None,
) -> dict[str, Any]:
    """Build a diversified calendar; candidates are never treated as fact-checked."""
    if not isinstance(candidates, list) or not candidates:
        raise ValueError("candidates must be a non-empty list")
    start = _validate_date(start_date)
    if isinstance(cadence_days, bool) or not isinstance(cadence_days, int) or cadence_days < 1:
        raise ValueError("cadence_days must be a positive integer")
    if not isinstance(formats, (tuple, list)) or not formats or any(x not in FORMATS for x in formats):
        raise ValueError("formats must contain SHORT and/or LONG")
    if episode_count is None:
        episode_count = len(candidates)
    if isinstance(episode_count, bool) or not isinstance(episode_count, int) or episode_count < 1:
        raise ValueError("episode_count must be a positive integer")

    blocked = [_normalise(x) for x in (existing_titles or []) if isinstance(x, str) and x.strip()]
    pool: list[dict[str, Any]] = []
    seen: list[str] = list(blocked)
    for raw in candidates:
        if not isinstance(raw, dict):
            continue
        title = raw.get("title")
        if not isinstance(title, str) or not title.strip():
            continue
        clean_title = title.strip()
        fingerprint = _normalise(clean_title)
        if not fingerprint or any(
            difflib.SequenceMatcher(None, fingerprint, prior).ratio() >= 0.88
            for prior in seen
        ):
            continue
        seen.append(fingerprint)
        pool.append({**raw, "title": clean_title})

    if len(pool) < episode_count:
        raise ValueError(
            f"Not enough distinct candidates: need {episode_count}, found {len(pool)} after deduplication"
        )

    # Greedy score-first selection with category diversification as a tie-breaker.
    pool.sort(key=_candidate_score, reverse=True)
    selected: list[dict[str, Any]] = []
    previous_pillar = None
    while len(selected) < episode_count:
        choice_index = next(
            (i for i, item in enumerate(pool)
             if not previous_pillar or str(item.get("pillar", "")).casefold() != previous_pillar),
            0,
        )
        chosen = pool.pop(choice_index)
        selected.append(chosen)
        previous_pillar = str(chosen.get("pillar", "")).casefold()

    episodes = []
    for index, item in enumerate(selected):
        episodes.append({
            "episode_number": index + 1,
            "planned_date": (start + dt.timedelta(days=index * cadence_days)).isoformat(),
            "format": formats[index % len(formats)],
            "title": item["title"],
            "pillar": str(item.get("pillar", "needs-manual-classification")),
            "source_url": str(item.get("url", "")),
            "source_publisher": str(item.get("publisher", "")),
            "candidate_score": _candidate_score(item),
            "editorial_status": "PLANNED_NOT_REVIEWED",
            "human_review_required": True,
            "publication": "NOT_PUBLISHED",
        })

    return {
        "plan_version": 1,
        "series_start_date": start.isoformat(),
        "cadence_days": cadence_days,
        "episode_count": len(episodes),
        "formats": list(formats),
        "episodes": episodes,
        "safety": {
            "research_candidates_are_not_fact_checked": True,
            "human_editorial_review_required": True,
            "automatic_rendering": False,
            "platform_scheduling": False,
            "publication": "NOT_PUBLISHED",
        },
    }


def render_markdown(plan: dict[str, Any]) -> str:
    lines = [
        "# Wealth Factory — calendrier de série",
        "",
        f"- Début : {plan['series_start_date']}",
        f"- Cadence : un épisode tous les {plan['cadence_days']} jours",
        f"- Épisodes planifiés : {plan['episode_count']}",
        "- Statut : planification uniquement — aucune vidéo publiée",
        "",
        "| # | Date prévue | Format | Sujet | Pilier |",
        "|---:|---|---|---|---|",
    ]
    for episode in plan["episodes"]:
        title = episode["title"].replace("|", "\\|")
        pillar = episode["pillar"].replace("|", "\\|")
        lines.append(
            f"| {episode['episode_number']} | {episode['planned_date']} | "
            f"{episode['format']} | {title} | {pillar} |"
        )
    lines += [
        "",
        "## Contrôles obligatoires avant production",
        "",
        "- Vérifier les faits et les sources primaires.",
        "- Contrôler l'originalité par rapport aux vidéos déjà publiées.",
        "- Valider l'angle, la promesse au spectateur et les droits des médias.",
        "- Faire approuver chaque brief avant le rendu et chaque vidéo avant publication.",
        "",
        "Ce calendrier ne réserve aucun créneau sur une plateforme et ne publie rien.",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Plan a review-first Wealth Factory video series.")
    parser.add_argument("--input", required=True, type=Path, help="JSON file containing a candidates array.")
    parser.add_argument("--start-date", required=True, help="Series start date (YYYY-MM-DD).")
    parser.add_argument("--episodes", type=int, default=None, help="Number of episodes to plan.")
    parser.add_argument("--cadence-days", type=int, default=3)
    parser.add_argument("--format", dest="formats", action="append", choices=FORMATS,
                        help="Repeat to define the format rotation; default SHORT,LONG.")
    parser.add_argument("--existing-titles", type=Path, help="Optional JSON array of previously covered titles.")
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()

    try:
        payload = json.loads(args.input.read_text(encoding="utf-8"))
        candidates = payload.get("candidates") if isinstance(payload, dict) else None
        existing = json.loads(args.existing_titles.read_text(encoding="utf-8")) if args.existing_titles else []
        plan = build_series_plan(
            candidates, args.start_date, args.episodes, args.cadence_days,
            tuple(args.formats or FORMATS), existing,
        )
    except (OSError, ValueError, TypeError) as exc:
        raise SystemExit(f"Series planning failed: {exc}") from exc

    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "series-plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (args.output_dir / "series-calendar.md").write_text(render_markdown(plan), encoding="utf-8")
    print(f"Planned {plan['episode_count']} episodes. Review required; nothing was rendered or published.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
