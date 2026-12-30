"""Source-grounded, deterministic first-draft builder for Wealth Factory.

This is an editorial drafting aid, not an LLM: factual claim text is preserved
verbatim, every claim must reference supplied sources, and hooks add no facts.
"""
from __future__ import annotations

import re
from typing import Any

PILLARS = {
    "personal-finance", "business-building", "income-skills",
    "entrepreneurship", "financial-literacy", "case-studies",
}


def _required_text(data: dict[str, Any], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"'{key}' must be non-empty text.")
    return value.strip()


def _slug(value: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    if not 3 <= len(value) <= 48:
        raise ValueError("episode_id must be 3–48 lowercase letters, digits or hyphens.")
    return value


def build_source_grounded_draft(
    *, title: str, pillar: str, audience: str, angle: str,
    sources: list[dict[str, Any]], claims: list[dict[str, Any]],
    cta: str, episode_id: str | None = None,
) -> dict[str, Any]:
    """Build a reviewable editorial brief without inventing factual claims.

    The caller supplies researched sources and claim wording. This function
    checks links, creates three non-factual hook options, and turns each claim
    into a narration beat carrying its source claim ID.
    """
    title = title.strip() if isinstance(title, str) else ""
    audience = audience.strip() if isinstance(audience, str) else ""
    angle = angle.strip() if isinstance(angle, str) else ""
    cta = cta.strip() if isinstance(cta, str) else ""
    if not all((title, audience, angle, cta)):
        raise ValueError("title, audience, angle and cta are required.")
    if pillar not in PILLARS:
        raise ValueError(f"Unsupported editorial pillar: {pillar}.")
    if not isinstance(sources, list) or not sources:
        raise ValueError("At least one researched source is required.")
    if not isinstance(claims, list) or not claims:
        raise ValueError("At least one reviewed claim is required.")

    source_ids: set[str] = set()
    for source in sources:
        if not isinstance(source, dict):
            raise ValueError("Every source must be an object.")
        sid = _required_text(source, "id")
        for field in ("title", "publisher", "url", "source_type", "accessed_at"):
            _required_text(source, field)
        if sid in source_ids:
            raise ValueError(f"Duplicate source id: {sid}.")
        source_ids.add(sid)

    normalized_claims: list[dict[str, Any]] = []
    for index, claim in enumerate(claims, 1):
        if not isinstance(claim, dict):
            raise ValueError(f"Claim #{index} must be an object.")
        cid = _required_text(claim, "id")
        text = _required_text(claim, "text")
        linked = claim.get("source_ids")
        if not isinstance(linked, list) or not linked:
            raise ValueError(f"Claim {cid} must link to at least one source.")
        if any(not isinstance(sid, str) or sid not in source_ids for sid in linked):
            raise ValueError(f"Claim {cid} references an unknown source.")
        normalized_claims.append({
            "id": cid, "text": text,
            "type": claim.get("type", "general"),
            "source_ids": list(dict.fromkeys(linked)),
        })

    hooks = [
        f"Vous voulez comprendre {title.lower()} ? Voici les éléments à examiner.",
        f"Avant de vous lancer dans {title.lower()}, voici ce qu'il faut vérifier.",
        f"Le sujet du jour : {title}. Regardons les faits avant de tirer une conclusion.",
    ]
    beats = [
        {"narration": claim["text"], "claim_ids": [claim["id"]]}
        for claim in normalized_claims
    ]
    return {
        "episode_id": episode_id or _slug(title),
        "title": title,
        "pillar": pillar,
        "audience": audience,
        "angle": angle,
        "hook": hooks[0],
        "hook_options": hooks,
        "cta": cta,
        "style": "explainer-2d",
        "sources": sources,
        "claims": normalized_claims,
        "beats": beats,
        "fact_check": {"status": "pending"},
        "drafting_mode": "deterministic-source-grounded",
        "drafting_notice": (
            "Draft generated from user-supplied reviewed claims. Claim wording is "
            "preserved; hooks add no factual assertions. Human fact-check and "
            "editorial review are required before production or publication."
        ),
    }
