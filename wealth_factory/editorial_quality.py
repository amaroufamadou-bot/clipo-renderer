"""Required editorial-design checks for every new Wealth Factory episode."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from wealth_factory.domain_profiles import get_domain_profile

SUPPORTED_DOMAINS = {"finance", "business", "technology", "history", "sports", "education", "science", "health", "law", "gaming", "culture", "travel"}

FORMATS = {
    "EXPLAINER", "CASE_STUDY", "DEEP_DIVE", "EXPERIMENT",
    "COMPARISON", "MYTH_VS_REALITY", "DOCUMENTARY",
}


def validate_editorial_quality(brief: Any) -> list[str]:
    """Validate editorial decisions and explicitly preserve pending human checks."""
    if not isinstance(brief, dict):
        return ["Editorial quality gate: brief must be an object."]
    errors: list[str] = []
    plan = brief.get("editorial_plan")
    if not isinstance(plan, dict):
        return ["Editorial quality gate: required editorial_plan object is missing."]

    domain = brief.get("domain", "finance")
    profile = plan.get("domain_profile")
    if domain not in SUPPORTED_DOMAINS:
        errors.append("Editorial plan: unsupported domain.")
    else:
        try:
            profile = profile if isinstance(profile, dict) and profile.get("domain") == domain else get_domain_profile(domain)
        except ValueError:
            errors.append("Editorial plan: could not resolve the domain profile.")
            profile = {}
        for field in ("editorial_focus", "source_priority", "visual_vocabulary", "human_checks"):
            value = profile.get(field)
            if not value or (isinstance(value, list) and not all(isinstance(item, str) and item.strip() for item in value)):
                errors.append(f"Editorial plan: domain_profile.{field} must be populated.")
        if profile.get("human_review_required") is not True:
            errors.append("Editorial plan: domain profile must require human review.")

    fmt = plan.get("format")
    if not isinstance(fmt, str) or fmt not in FORMATS:
        errors.append("Editorial plan: format must be one of " + ", ".join(sorted(FORMATS)) + ".")

    for field, minimum in (
        ("viewer_promise", 50),
        ("distinctive_value", 60),
        ("previous_video_comparison", 60),
        ("visual_storytelling", 40),
        ("source_citation_plan", 40),
        ("financial_limits_and_risks", 50),
    ):
        value = plan.get(field)
        if not isinstance(value, str) or len(value.strip()) < minimum:
            errors.append(f"Editorial plan: '{field}' must contain at least {minimum} characters.")

    arc = plan.get("narrative_arc")
    if not isinstance(arc, list) or len(arc) < 4 or any(not isinstance(x, str) for x in arc):
        errors.append("Editorial plan: narrative_arc must contain at least four named stages.")
    else:
        normalized = [x.strip().upper() for x in arc]
        if len(set(normalized)) != len(normalized):
            errors.append("Editorial plan: narrative_arc stages must be distinct.")
        if normalized[0] != "HOOK" or normalized[-1] != "CTA":
            errors.append("Editorial plan: narrative_arc must begin with HOOK and end with CTA.")
        if not {"CONTEXT", "EXPLANATION"}.issubset(set(normalized)):
            errors.append("Editorial plan: narrative_arc must include CONTEXT and EXPLANATION.")

    devices = plan.get("retention_devices")
    allowed_devices = {
        "OPEN_LOOP", "CONCRETE_EXAMPLE", "VISUAL_REVEAL", "PATTERN_INTERRUPT",
        "GUIDING_QUESTION", "COMPARISON", "PROGRESS_RECAP", "CASE_TURN",
    }
    if not isinstance(devices, list) or len(set(x for x in devices if isinstance(x, str))) < 2:
        errors.append("Editorial plan: at least two distinct retention_devices are required.")
    elif any(x not in allowed_devices for x in devices):
        errors.append("Editorial plan: retention_devices contains an unsupported value.")

    voice = plan.get("voice_and_audio")
    if not isinstance(voice, dict):
        errors.append("Editorial plan: voice_and_audio object is required.")
    else:
        if voice.get("language") != "fr-FR":
            errors.append("Voice plan: language must be fr-FR for Wealth Factory.")
        for field, minimum in (("narrator_direction", 40), ("brand_pronunciation", 20)):
            value = voice.get(field)
            if not isinstance(value, str) or len(value.strip()) < minimum:
                errors.append(f"Voice plan: '{field}' must contain at least {minimum} characters.")
        if "Wealth Factory" not in str(voice.get("brand_pronunciation", "")):
            errors.append("Voice plan: brand_pronunciation must explicitly cover 'Wealth Factory'.")
        for field in ("continuous_narration_checked", "silence_reviewed", "music_sfx_rights_reviewed"):
            if not isinstance(voice.get(field), bool):
                errors.append(f"Voice plan: '{field}' must be an explicit boolean.")
        if voice.get("human_review_required") is not True:
            errors.append("Voice plan: human_review_required must be true until the rendered video is reviewed.")

    return errors


def write_editorial_plan(brief: dict[str, Any], destination: Path) -> None:
    plan = brief["editorial_plan"]
    voice = plan["voice_and_audio"]
    profile = plan.get("domain_profile") or get_domain_profile(brief.get("domain", "finance"))
    lines = [
        "# Wealth Factory — editorial production plan",
        "",
        f"- Format: {plan['format']}",
        f"- Domain: {profile['label']}",
        f"- Domain focus: {profile['editorial_focus']}",
        "- Preferred sources: " + ", ".join(profile['source_priority']),
        "- Visual vocabulary: " + ", ".join(profile['visual_vocabulary']),
        "- Domain-specific human checks: " + " ".join(profile['human_checks']),
        f"- Viewer promise: {plan['viewer_promise']}",
        f"- Distinctive value: {plan['distinctive_value']}",
        f"- Difference from previous videos: {plan['previous_video_comparison']}",
        f"- Visual storytelling: {plan['visual_storytelling']}",
        f"- Source/citation plan: {plan['source_citation_plan']}",
        f"- Financial limits and risks: {plan['financial_limits_and_risks']}",
        "",
        "## Narrative arc",
        "",
    ]
    lines.extend(f"{index}. {stage}" for index, stage in enumerate(plan["narrative_arc"], 1))
    lines.extend(["", "## Retention devices", ""])
    lines.extend(f"- {item}" for item in plan["retention_devices"])
    pacing = plan.get("narration_pacing", {})
    lines.extend([
        "", "## Narration pacing estimate", "",
        f"- Target pace: {pacing.get('target_words_per_minute', 'NOT SET')} words/minute",
        f"- Supplied narration words: {pacing.get('estimated_word_count', 'NOT SET')}",
        f"- Estimated duration: {pacing.get('estimated_duration_seconds', 'NOT SET')} seconds",
        f"- Limitation: {pacing.get('note', 'No timing estimate supplied.')}",
        "", "## Voice and audio", "",
        f"- Language: {voice['language']}",
        f"- Narrator direction: {voice['narrator_direction']}",
        f"- Brand pronunciation: {voice['brand_pronunciation']}",
        f"- Continuous narration reviewed: {'YES' if voice['continuous_narration_checked'] else 'PENDING'}",
        f"- Unintended silence reviewed: {'YES' if voice['silence_reviewed'] else 'PENDING'}",
        f"- Music/SFX rights reviewed: {'YES' if voice['music_sfx_rights_reviewed'] else 'PENDING'}",
        f"- Human review required: {'YES' if voice['human_review_required'] else 'NO'}",
        "", "## Final human review", "",
        "- [ ] Verify factual claims against cited sources.",
        "- [ ] Listen to the complete narration and check pronunciation.",
        "- [ ] Check the full audio track for gaps, cut-offs and unintended silence.",
        "- [ ] Confirm music, sound effects, fonts and visual asset rights.",
        "- [ ] Watch the complete exported video, including opening, transitions and ending.",
        "- [ ] Check subtitles, pacing, visual relevance and final metadata.",
        "",
        "> This plan records editorial intent. It is not proof of factual accuracy, originality, rights ownership, or monetization eligibility.",
        "",
    ])
    (destination / "editorial-plan.md").write_text("\n".join(lines), encoding="utf-8")
