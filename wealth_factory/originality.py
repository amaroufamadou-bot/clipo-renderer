"""Deterministic near-duplicate screening against existing episode scripts."""
from __future__ import annotations
import re
from pathlib import Path

TOKEN_RE = re.compile(r"[a-z0-9']+")
SHINGLE_SIZE = 4
MAX_OVERLAP = 0.28

def tokens(text: str) -> list[str]:
    return TOKEN_RE.findall(text.casefold())

def shingles(text: str) -> set[tuple[str, ...]]:
    words = tokens(text)
    return {tuple(words[i:i + SHINGLE_SIZE]) for i in range(max(0, len(words) - SHINGLE_SIZE + 1))}

def overlap_score(left: str, right: str) -> float:
    a, b = shingles(left), shingles(right)
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))

def check_episode_originality(brief: dict, episodes_root: Path) -> list[str]:
    narration = " ".join([
        str(brief.get("hook", "")),
        *(str(beat.get("narration", "")) for beat in brief.get("beats", []) if isinstance(beat, dict)),
        str(brief.get("cta", "")),
    ])
    if len(tokens(narration)) < 30:
        return ["Originality screening requires at least 30 narration words."]
    if not episodes_root.exists():
        return []
    blockers = []
    current_id = str(brief.get("episode_id", ""))
    candidates = sorted(
        p for p in episodes_root.rglob("*")
        if p.is_file() and p.suffix.lower() in {".md", ".txt"}
        and p.name.lower().startswith(("script", "narration"))
        and p.parent.name != current_id
    )
    for candidate in candidates:
        try:
            previous = candidate.read_text(encoding="utf-8")
        except OSError:
            blockers.append(f"Could not inspect archive script: {candidate.relative_to(episodes_root)}.")
            continue
        score = overlap_score(narration, previous)
        if score > MAX_OVERLAP:
            blockers.append(
                f"Possible near-duplicate with {candidate.relative_to(episodes_root)} "
                f"(four-word shingle overlap {score:.0%}; limit {MAX_OVERLAP:.0%})."
            )
    return blockers
