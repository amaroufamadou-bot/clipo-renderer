"""Editorial profiles for cross-domain CLIPO episode planning.

Profiles guide structure and review; they do not research, verify claims, or
make the renderer a domain expert. All factual claims remain source-linked.
"""
from __future__ import annotations

from typing import Any

DOMAIN_PROFILES: dict[str, dict[str, Any]] = {
    "finance": {
        "label": "Finance and economics",
        "editorial_focus": "Explain mechanisms, assumptions, fees, risks and uncertainty; avoid personalized investment promises.",
        "source_priority": ["regulator", "central bank", "official statistics", "company filing", "peer-reviewed research"],
        "visual_vocabulary": ["data chart", "cash-flow diagram", "timeline", "risk-versus-return comparison"],
        "human_checks": ["Verify dates, units, fees, risk disclosures and any performance comparison."],
        "high_risk_claim_types": ["financial", "statistic"],
    },
    "business": {
        "label": "Business and entrepreneurship",
        "editorial_focus": "Show the business model, customer problem, operating constraints, economics and trade-offs.",
        "source_priority": ["company filing", "official registry", "primary interview", "market study", "reputable reporting"],
        "visual_vocabulary": ["business model diagram", "process map", "customer journey", "unit-economics chart"],
        "human_checks": ["Distinguish reported company figures from estimates and promotional claims."],
        "high_risk_claim_types": ["financial", "statistic", "legal"],
    },
    "technology": {
        "label": "Technology and artificial intelligence",
        "editorial_focus": "Explain how the technology works, what is demonstrated, what remains uncertain and who is affected.",
        "source_priority": ["technical documentation", "research paper", "standards body", "release notes", "reproducible benchmark"],
        "visual_vocabulary": ["system architecture", "data flow", "interface demonstration", "before-and-after comparison"],
        "human_checks": ["Check product versions, benchmark methodology, limitations and whether demonstrations are reproducible."],
        "high_risk_claim_types": ["statistic"],
    },
    "history": {
        "label": "History and geopolitics",
        "editorial_focus": "Establish chronology, actors, context, competing interpretations and the distinction between evidence and debate.",
        "source_priority": ["archival primary source", "museum or archive", "academic publication", "scholarly reference work"],
        "visual_vocabulary": ["annotated map", "chronology", "archival document", "location and actor diagram"],
        "human_checks": ["Verify dates, quotations, translations, attribution and contested historical interpretations."],
        "high_risk_claim_types": ["historical", "statistic"],
    },
    "sports": {
        "label": "Sport",
        "editorial_focus": "Connect performance, tactics, context and statistics without overstating what a sample proves.",
        "source_priority": ["official league or federation", "official match data", "team or athlete statement", "reputable sports reporting"],
        "visual_vocabulary": ["tactical board", "match timeline", "stat comparison", "movement diagram"],
        "human_checks": ["Verify competition, season, athlete identity, units and statistical sample size."],
        "high_risk_claim_types": ["statistic"],
    },
    "education": {
        "label": "Education and learning",
        "editorial_focus": "Teach one clear learning outcome through explanation, worked example, practice and recap.",
        "source_priority": ["official curriculum", "university resource", "textbook", "peer-reviewed education research"],
        "visual_vocabulary": ["step-by-step diagram", "worked example", "concept map", "knowledge check"],
        "human_checks": ["Check terminology, worked examples, accessibility and alignment with the intended learner level."],
        "high_risk_claim_types": ["statistic"],
    },
    "science": {
        "label": "Science",
        "editorial_focus": "Separate observation, hypothesis, method, result, uncertainty and scientific consensus.",
        "source_priority": ["peer-reviewed paper", "systematic review", "research institution", "official dataset"],
        "visual_vocabulary": ["process diagram", "experimental setup", "scale comparison", "evidence chart"],
        "human_checks": ["Check study design, sample size, uncertainty, replication and whether correlation is presented as causation."],
        "high_risk_claim_types": ["statistic", "medical"],
    },
    "health": {
        "label": "Health and wellbeing",
        "editorial_focus": "Provide general education, distinguish evidence strength and avoid diagnosis or individualized treatment advice.",
        "source_priority": ["public health authority", "clinical guideline", "systematic review", "peer-reviewed study"],
        "visual_vocabulary": ["anatomical or process diagram", "evidence ladder", "risk communication chart"],
        "human_checks": ["Require qualified human review; verify current guidance, contraindications and population limits."],
        "high_risk_claim_types": ["medical", "statistic"],
    },
    "law": {
        "label": "Law and regulation",
        "editorial_focus": "Explain jurisdiction, applicable text, effective date, exceptions and the difference between information and legal advice.",
        "source_priority": ["official legislation", "court decision", "regulator", "official legal guidance"],
        "visual_vocabulary": ["decision tree", "procedure timeline", "jurisdiction map", "document walkthrough"],
        "human_checks": ["Require legal review; verify jurisdiction, current text, effective date and exceptions."],
        "high_risk_claim_types": ["legal", "statistic"],
    },
    "gaming": {
        "label": "Gaming",
        "editorial_focus": "Explain gameplay, mechanics, strategy, updates or community context with clear version/platform context.",
        "source_priority": ["official patch notes", "developer documentation", "in-game evidence", "reproducible gameplay test"],
        "visual_vocabulary": ["gameplay sequence", "mechanic breakdown", "map annotation", "build comparison"],
        "human_checks": ["Check game version, platform, settings, footage rights and whether a strategy is reproducible."],
        "high_risk_claim_types": ["statistic"],
    },
    "culture": {
        "label": "Culture and entertainment",
        "editorial_focus": "Provide context, interpretation and attribution while distinguishing fact, opinion and criticism.",
        "source_priority": ["primary work", "creator or institution statement", "official credits", "reputable cultural reporting"],
        "visual_vocabulary": ["reference timeline", "thematic comparison", "annotated excerpt", "context board"],
        "human_checks": ["Verify credits, quotations, release details, context and copyright permissions."],
        "high_risk_claim_types": ["statistic"],
    },
    "travel": {
        "label": "Travel and tourism",
        "editorial_focus": "Combine practical context, geography, seasonality, costs and clear limits on changing information.",
        "source_priority": ["official tourism office", "transport operator", "government travel advice", "venue or provider"],
        "visual_vocabulary": ["route map", "itinerary timeline", "cost breakdown", "location comparison"],
        "human_checks": ["Recheck prices, opening times, access conditions, safety advice and seasonal availability before release."],
        "high_risk_claim_types": ["statistic", "legal"],
    },
}

def get_domain_profile(domain: str) -> dict[str, Any]:
    """Return a defensive copy of a supported domain profile."""
    key = domain.strip().lower() if isinstance(domain, str) else ""
    if key not in DOMAIN_PROFILES:
        raise ValueError(f"Unsupported domain: {domain}. Supported domains: {', '.join(sorted(DOMAIN_PROFILES))}.")
    profile = DOMAIN_PROFILES[key]
    return {
        "domain": key,
        "label": profile["label"],
        "editorial_focus": profile["editorial_focus"],
        "source_priority": list(profile["source_priority"]),
        "visual_vocabulary": list(profile["visual_vocabulary"]),
        "human_checks": list(profile["human_checks"]),
        "high_risk_claim_types": list(profile["high_risk_claim_types"]),
        "human_review_required": True,
    }
