"""Required editorial-design checks for every new Wealth Factory episode."""
from __future__ import annotations

from pathlib import Path
from typing import Any

FORMATS = {
    "EXPLAINER", "CASE_STUDY", "DEEP_DIVE", "EXPERIMENT",
    "COMPARISON", "MYTH_VS_REALITY", "DOCUMENTARY",
}


def validate_editorial_quality(brief: Any) -> list[str]:
    """Validate the presence and structure of editorial decisions.

    This checks declarations and structure, not whether a human's statements are true.
    """
    if not isinstance(brief, dict):
        return ["Editorial quality gate: brief must be an object."]
    errors: list[str] = []
    plan = brief.get("editorial_plan")
    if not isinstance(plan, dict):
        return ["Editorial quality gate: required editorial_plan object is missing."]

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
    required_stages = {"HOOK", "CONTEXT", "EXPLANATION", "EXAMPLE", "IMPLICATION", "CTA"}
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
            if voice.get(field) is not True:
                errors.append(f"Voice plan: '{field}' must be explicitly true.")

    return errors


def write_editorial_plan(brief: dict[str, Any], destination: Path) -> None:
    plan = brief["editorial_plan"]
    lines = [
        "# Wealth Factory — editorial production plan",
        "",
        f"- Format: {plan['format']}",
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
    voice = plan["voice_and_audio"]
    lines.extend([
        "", "## Voice and audio", "",
        f"- Language: {voice['language']}",
        f"- Narrator direction: {voice['narrator_direction']}",
        f"- Brand pronunciation: {voice['brand_pronunciation']}",
        "- Continuous narration reviewed: YES",
        "- Unintended silence reviewed: YES",
        "- Music/SFX rights reviewed: YES",
        "", "## Final human review", "",
        "- [ ] The opening creates a clear reason to keep watching.",
        "- [ ] Every section advances the story; no filler or repeated point.",
        "- [ ] Examples, calculations and financial assumptions are understandable.",
        "- [ ] Fees, risks, limits and uncertainty are stated where relevant.",
        "- [ ] The narration remains continuous and correctly pronounced.",
        "- [ ] Visuals illustrate the spoken point and evolve with the story.",
        "- [ ] The complete video has been watched before release.",
        "",
        "> This plan records editorial intent. It is not proof of factual accuracy, originality, rights ownership, or monetization eligibility.",
        "",
    ])
    (destination / "editorial-plan.md").write_text("\n".join(lines), encoding="utf-8")
