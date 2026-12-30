"""Source-grounded, deterministic first-draft builder for Wealth Factory.

This is an editorial drafting aid, not an LLM: factual claim text is preserved
verbatim, every claim must reference supplied sources, and hooks add no facts.
"""
from __future__ import annotations

import re
from typing import Any

from wealth_factory.domain_profiles import get_domain_profile

PILLARS = {
    "personal-finance", "business-building", "income-skills",
    "entrepreneurship", "financial-literacy", "case-studies", "general", "finance", "business", "technology", "history", "sports", "education", "science", "health", "law", "gaming", "culture", "travel",
}

FORMAT_PLANS = {
    "EXPLAINER": (["HOOK", "CONTEXT", "EXPLANATION", "CTA"], ["GUIDING_QUESTION", "VISUAL_REVEAL"]),
    "CASE_STUDY": (["HOOK", "CONTEXT", "EXPLANATION", "CASE_TURN", "CTA"], ["CONCRETE_EXAMPLE", "CASE_TURN"]),
    "DEEP_DIVE": (["HOOK", "CONTEXT", "EXPLANATION", "PROGRESS_RECAP", "CTA"], ["OPEN_LOOP", "PROGRESS_RECAP"]),
    "EXPERIMENT": (["HOOK", "CONTEXT", "EXPLANATION", "RESULT", "CTA"], ["OPEN_LOOP", "VISUAL_REVEAL"]),
    "COMPARISON": (["HOOK", "CONTEXT", "EXPLANATION", "COMPARISON", "CTA"], ["COMPARISON", "GUIDING_QUESTION"]),
    "MYTH_VS_REALITY": (["HOOK", "CONTEXT", "EXPLANATION", "REALITY_CHECK", "CTA"], ["PATTERN_INTERRUPT", "VISUAL_REVEAL"]),
    "DOCUMENTARY": (["HOOK", "CONTEXT", "EXPLANATION", "CASE_TURN", "CTA"], ["OPEN_LOOP", "CONCRETE_EXAMPLE"]),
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
    cta: str, episode_id: str | None = None, format: str = "EXPLAINER",
    domain: str = "finance",
) -> dict[str, Any]:
    """Build a reviewable editorial brief without inventing factual claims."""
    title = title.strip() if isinstance(title, str) else ""
    audience = audience.strip() if isinstance(audience, str) else ""
    angle = angle.strip() if isinstance(angle, str) else ""
    cta = cta.strip() if isinstance(cta, str) else ""
    if not all((title, audience, angle, cta)):
        raise ValueError("title, audience, angle and cta are required.")
    if pillar not in PILLARS:
        raise ValueError(f"Unsupported editorial pillar: {pillar}.")
    domain_profile = get_domain_profile(domain)
    required_risk_types = set(domain_profile["high_risk_claim_types"])
    if format not in FORMAT_PLANS:
        raise ValueError(f"Unsupported editorial format: {format}.")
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
        claim_type = claim.get("type", "general")
        if claim_type in required_risk_types and not any(
            source.get("primary") is True or source.get("source_type") in {"primary", "official"}
            for source in sources if source.get("id") in linked
        ):
            raise ValueError(f"Claim {cid} is high-risk for domain {domain} and requires a primary or official source.")
        normalized_claims.append({
            "id": cid, "text": text,
            "type": claim_type,
            "source_ids": list(dict.fromkeys(linked)),
        })

    hooks = [
        f"Vous voulez comprendre {title.lower()} ? Voici les éléments à examiner.",
        f"Avant de vous lancer dans {title.lower()}, voici ce qu'il faut vérifier.",
        f"Le sujet du jour : {title}. Regardons les faits avant de tirer une conclusion.",
    ]
    beats = []
    total_narration_words = 0
    for claim_index, claim in enumerate(normalized_claims):
        word_count = len(re.findall(r"\b[\w'-]+\b", claim["text"]))
        total_narration_words += word_count
        beats.append({
            "narration": claim["text"],
            "claim_ids": [claim["id"]],
            "word_count": word_count,
            "estimated_duration_seconds": round(max(2.5, word_count / 125 * 60), 1),
            "visual_direction": (
                f"Illustrer avec {domain_profile['visual_vocabulary'][claim_index % len(domain_profile['visual_vocabulary'])]} ; "
                "afficher la source à l'écran sans ajouter de chiffre ou de fait absent du dossier."
            ),
        })
    estimated_narration_duration_seconds = round(total_narration_words / 125 * 60, 1)
    source_names = ", ".join(source["publisher"] for source in sources)
    narrative_arc, retention_devices = FORMAT_PLANS[format]
    editorial_plan = {
        "format": format,
        "viewer_promise": f"Aider {audience} à comprendre {title} en suivant l'angle annoncé : {angle}",
        "distinctive_value": (
            "Le script conserve les formulations factuelles validées par l'utilisateur, relie chaque "
            "séquence à ses identifiants de preuves et signale les vérifications qui restent humaines "
            "avant toute publication."
        ),
        "previous_video_comparison": (
            "Comparer manuellement ce sujet aux dernières vidéos de la chaîne avant validation : "
            "éviter le même angle, les mêmes exemples, la même accroche et les mêmes conclusions."
        ),
        "visual_storytelling": (
            "Associer chaque affirmation à un visuel dédié en utilisant le vocabulaire du domaine : "
            + ", ".join(domain_profile["visual_vocabulary"]) + ". Les visuels expliquent le propos sans ajouter de faits."
        ),
        "source_citation_plan": (
            f"Priorité documentaire du domaine : {', '.join(domain_profile['source_priority'])}. "
            f"Afficher les références pertinentes au moment de chaque affirmation. Sources fournies : "
            f"{source_names}. Vérifier que chaque page soutient exactement le texte."
        ),
        "financial_limits_and_risks": (
            "Ne pas transformer une explication en conseil personnalisé ni promettre de rendement. "
            "Faire vérifier les risques, les dates, les chiffres et les limites par un humain."
            if domain in {"finance", "business"} else
            "Respecter les limites propres au domaine, distinguer faits et interprétations, et faire vérifier les éléments sensibles par un humain."
        ),
        "domain_profile": domain_profile,
        "narrative_arc": narrative_arc,
        "retention_devices": retention_devices,
        "narration_pacing": {
            "target_words_per_minute": 125,
            "estimated_word_count": total_narration_words,
            "estimated_duration_seconds": estimated_narration_duration_seconds,
            "note": "Estimate based on supplied claim text only; hook, CTA, pauses and performance can change final duration.",
        },
        "voice_and_audio": {
            "language": "fr-FR",
            "narrator_direction": (
                "Voix française professionnelle, posée et naturelle ; articuler les notions, respecter "
                "les pauses et ne jamais accélérer artificiellement pour tenir la durée."
            ),
            "brand_pronunciation": "Prononcer distinctement Wealth Factory en anglais, sans le franciser.",
            "continuous_narration_checked": False,
            "silence_reviewed": False,
            "music_sfx_rights_reviewed": False,
            "human_review_required": True,
        },
    }
    return {
        "episode_id": episode_id or _slug(title),
        "title": title,
        "pillar": pillar,
        "audience": audience,
        "angle": angle,
        "hook": hooks[0],
        "hook_options": hooks,
        "cta": cta,
        "style": "explainer-2d" if domain in {"finance", "business", "education", "science"} else "editorial",
        "domain": domain,
        "editorial_format": format,
        "editorial_plan": editorial_plan,
        "sources": sources,
        "claims": normalized_claims,
        "beats": beats,
        "fact_check": {"status": "pending"},
        "drafting_mode": "deterministic-source-grounded",
        "drafting_notice": (
            "Draft generated from user-supplied reviewed claims. Claim wording is preserved; hooks add "
            "no factual assertions. Human fact-check and editorial review are required before production "
            "or publication."
        ),
    }
