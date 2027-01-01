from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path
from urllib.parse import urlparse
from typing import Any

HIGH_RISK = {"statistic", "financial", "legal", "platform-policy", "medical", "historical"}
EPISODE_ID = re.compile(r"^[a-z0-9][a-z0-9-]{2,47}$")
VALID_PILLARS = {"personal-finance", "business-building", "income-skills", "entrepreneurship", "financial-literacy", "case-studies", "general", "finance", "business", "technology", "history", "sports", "education", "science", "health", "law", "gaming", "culture", "travel"}


def validate_brief(brief: Any) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(brief, dict):
        return ["Brief must be a JSON object."], warnings
    for key in ("episode_id", "title", "pillar", "audience", "angle", "hook", "cta"):
        if not isinstance(brief.get(key), str) or not brief[key].strip():
            errors.append(f"Required non-empty field: {key}.")
    if isinstance(brief.get("pillar"), str) and brief["pillar"] not in VALID_PILLARS:
        errors.append(f"Unsupported editorial pillar: {brief['pillar']}.")
    domain = brief.get("domain", "finance")
    if not isinstance(domain, str) or domain not in {"finance", "business", "technology", "history", "sports", "education", "science", "health", "law", "gaming", "culture", "travel"}:
        errors.append("Unsupported or missing editorial domain.")
    style = brief.get("style", "explainer-2d")
    if not isinstance(style, str) or style not in {"explainer-2d", "navy-gold", "editorial", "terminal"}:
        errors.append("Unsupported renderer style.")
    character_assignments = brief.get("character_assignments")
    if character_assignments is not None:
        allowed_character_ids = {"naya", "max", "monsieur_frais", "elias"}
        if not isinstance(character_assignments, list):
            errors.append("character_assignments must be a JSON array.")
        else:
            for index, character_id in enumerate(character_assignments, 1):
                if character_id is not None and (not isinstance(character_id, str) or character_id not in allowed_character_ids):
                    errors.append(f"Invalid visual cameo character_id at position {index}.")
    episode_id = brief.get("episode_id", "")
    if isinstance(episode_id, str) and not EPISODE_ID.fullmatch(episode_id):
        errors.append("episode_id must be 3–48 lowercase letters, digits or hyphens.")

    sources = brief.get("sources", [])
    if not isinstance(sources, list):
        errors.append("sources must be a JSON array.")
        sources = []
    if not sources:
        errors.append("At least one source is required; unsupported claims cannot enter production.")
    source_by_id: dict[str, dict[str, Any]] = {}
    for index, source in enumerate(sources, 1):
        if not isinstance(source, dict):
            errors.append(f"Source #{index} must be an object.")
            continue
        sid = source.get("id")
        if not isinstance(sid, str) or not sid.strip():
            errors.append(f"Source #{index} has no id.")
            continue
        if sid in source_by_id:
            errors.append(f"Duplicate source id: {sid}.")
        source_by_id[sid] = source
        for key in ("title", "publisher", "url", "source_type", "accessed_at"):
            if not isinstance(source.get(key), str) or not source[key].strip():
                errors.append(f"Source {sid}: required field '{key}' is missing.")
        url = source.get("url", "")
        if isinstance(url, str) and url:
            parsed = urlparse(url)
            try:
                valid_port = parsed.port in (None, 443)
            except ValueError:
                valid_port = False
            if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or not valid_port:
                errors.append(f"Source {sid}: URL must be a valid HTTPS URL on port 443 without embedded credentials.")
        if not isinstance(source.get("source_type"), str):
            errors.append(f"Source {sid}: source_type must be text.")
        accessed = source.get("accessed_at", "")
        if isinstance(accessed, str) and accessed:
            try:
                dt.date.fromisoformat(accessed)
            except ValueError:
                errors.append(f"Source {sid}: accessed_at must be a real YYYY-MM-DD date.")

    claims = brief.get("claims", [])
    if not isinstance(claims, list):
        errors.append("claims must be a JSON array.")
        claims = []
    if not claims:
        errors.append("At least one explicit, source-linked claim is required.")
    claim_by_id: dict[str, dict[str, Any]] = {}
    for index, claim in enumerate(claims, 1):
        if not isinstance(claim, dict):
            errors.append(f"Claim #{index} must be an object.")
            continue
        cid = claim.get("id")
        if not isinstance(cid, str) or not cid.strip():
            errors.append(f"Claim #{index} has no id.")
            continue
        if cid in claim_by_id:
            errors.append(f"Duplicate claim id: {cid}.")
        claim_by_id[cid] = claim
        if not isinstance(claim.get("text"), str) or not claim["text"].strip():
            errors.append(f"Claim {cid}: text is required.")
        kind = claim.get("type", "general")
        if not isinstance(kind, str) or kind not in {"general", "statistic", "financial", "legal", "platform-policy", "historical", "medical"}:
            errors.append(f"Claim {cid}: unsupported claim type '{kind}'.")
        source_ids = claim.get("source_ids", [])
        if not isinstance(source_ids, list) or not source_ids:
            errors.append(f"Claim {cid}: at least one source_id is required.")
            source_ids = []
        linked = []
        for source_id in source_ids:
            if not isinstance(source_id, str) or source_id not in source_by_id:
                errors.append(f"Claim {cid}: unknown source id '{source_id}'.")
            else:
                linked.append(source_by_id[source_id])
        if isinstance(kind, str) and kind in HIGH_RISK and linked and not any(
            source.get("primary") is True or (isinstance(source.get("source_type"), str) and source.get("source_type") in {"primary", "official"})
            for source in linked
        ):
            errors.append(f"Claim {cid}: {kind} claims require a primary or official source.")
        if kind == "platform-policy" and linked and not any(
            source.get("source_type") == "official" for source in linked
        ):
            errors.append(f"Claim {cid}: platform-policy claims require an official platform source.")

    beats = brief.get("beats", [])
    if not isinstance(beats, list) or not beats:
        errors.append("At least one narration beat is required.")
        beats = []
    used_claims: set[str] = set()
    for index, beat in enumerate(beats, 1):
        if not isinstance(beat, dict) or not isinstance(beat.get("narration"), str) or not beat["narration"].strip():
            errors.append(f"Beat #{index} needs non-empty narration.")
            continue
        speaker_id = beat.get("character_id", "student_hustler")
        if speaker_id not in {"student_hustler", "naya", "max", "monsieur_frais", "elias"}:
            errors.append(f"Beat #{index}: unknown character_id '{speaker_id}'.")
        elif speaker_id != "student_hustler" and brief.get("multivoice_test_only") is not True:
            errors.append(f"Beat #{index}: secondary-character dialogue is test-only until the full voice/face audit passes.")
        ids = beat.get("claim_ids", [])
        if not isinstance(ids, list):
            errors.append(f"Beat #{index}: claim_ids must be an array.")
            continue
        if not ids:
            errors.append(f"Beat #{index}: at least one source-linked claim_id is required.")
        for cid in ids:
            if not isinstance(cid, str) or cid not in claim_by_id:
                errors.append(f"Beat #{index}: unknown claim id '{cid}'.")
            else:
                used_claims.add(cid)
    for cid in claim_by_id:
        if cid not in used_claims:
            errors.append(f"Claim {cid} is not attached to any narration beat.")

    word_count = len(re.findall(r"\b[\w'-]+\b", " ".join(
        [str(brief.get("hook", "")), *(b.get("narration", "") for b in beats if isinstance(b, dict)), str(brief.get("cta", ""))]
    )))
    if word_count < 30:
        errors.append(f"Script is too short ({word_count} words); minimum is 30.")
    if word_count > 170:
        warnings.append(f"Script has {word_count} words; check pacing for a Short.")
    fact_check = brief.get("fact_check", {})
    if not isinstance(fact_check, dict) or fact_check.get("status") != "completed":
        warnings.append("Human fact-check is pending; this package must not be published.")
    else:
        if not isinstance(fact_check.get("reviewer"), str) or not fact_check["reviewer"].strip():
            errors.append("Completed fact-check requires a named reviewer.")
        reviewed_at = fact_check.get("reviewed_at")
        try:
            parsed_review = dt.datetime.fromisoformat(reviewed_at.replace("Z", "+00:00")) if isinstance(reviewed_at, str) else None
            if parsed_review is None or parsed_review.tzinfo is None or parsed_review.utcoffset() is None:
                raise ValueError
        except (TypeError, ValueError, OverflowError):
            errors.append("Completed fact-check requires an ISO-8601 timestamp with timezone.")
    if "video_number" in brief or "creative_mode" in brief:
        from wealth_factory.cadence import validate_assignment
        try:
            validate_assignment(brief.get("video_number"), brief.get("creative_mode"))
        except (TypeError, ValueError) as exc:
            errors.append(f"Invalid creative cadence assignment: {exc}")
        if brief.get("creative_mode") == "EXPERIMENTAL":
            for key in ("experiment_note", "distinctive_value"):
                if not isinstance(brief.get(key), str) or len(brief[key].strip()) < 20:
                    errors.append(f"EXPERIMENTAL brief requires '{key}' with at least 20 characters.")
    return errors, warnings


def compile_episode(brief: dict[str, Any], output_root: Path) -> tuple[Path, list[str]]:
    errors, warnings = validate_brief(brief)
    if brief.get("drafting_mode") == "deterministic-source-grounded":
        from wealth_factory.editorial_quality import validate_editorial_quality, write_editorial_plan
        errors.extend(validate_editorial_quality(brief))
    if errors:
        raise ValueError("\n".join(errors))
    episode_id = brief["episode_id"]
    destination = (output_root / episode_id).resolve()
    root = output_root.resolve()
    if destination == root or root not in destination.parents:
        raise ValueError("Unsafe episode output path.")
    destination.mkdir(parents=True, exist_ok=True)
    renderer_input = {
        "title": brief["title"].strip(),
        "hook": brief["hook"].strip(),
        "script": "\n".join(beat["narration"].strip() for beat in brief["beats"]),
        "cta": brief["cta"].strip(),
        "style": brief.get("style", "explainer-2d"),
    }
    if "character_assignments" in brief:
        renderer_input["character_assignments"] = brief["character_assignments"]
    if any(beat.get("character_id", "student_hustler") != "student_hustler" for beat in brief["beats"]):
        renderer_input["dialogue_segments"] = [
            {"kind": "ACCROCHE", "character_id": "student_hustler", "text": brief["hook"].strip()},
            *[
                {"kind": "EXPLICATION", "character_id": beat.get("character_id", "student_hustler"),
                 "text": beat["narration"].strip()}
                for beat in brief["beats"]
            ],
            {"kind": "APPEL À L'ACTION", "character_id": "student_hustler", "text": brief["cta"].strip()},
        ]
        renderer_input["multivoice_test_only"] = bool(brief.get("multivoice_test_only") is True)
    (destination / "render-input.json").write_text(
        json.dumps(renderer_input, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    narration = "\n\n".join((renderer_input["hook"], renderer_input["script"], renderer_input["cta"]))
    (destination / "narration-fr.txt").write_text(narration + "\n", encoding="utf-8")
    lines = [
        f"# Research dossier — {brief['title']}", "",
        f"- Episode: {episode_id}",
        f"- Pillar: {brief['pillar']}",
        f"- Audience: {brief['audience']}",
        f"- Editorial angle: {brief['angle']}",
    ]
    if "video_number" in brief:
        lines.extend([f"- Channel video number: {brief['video_number']}", f"- Creative mode: {brief['creative_mode']}"])
    if brief.get("creative_mode") == "EXPERIMENTAL":
        lines.extend(["", "## Experiment", "", brief["experiment_note"], "", "## Distinctive viewer value", "", brief["distinctive_value"]])
    lines.extend(["- Status: DRAFT — human fact-check and video QA required", "", "## Claims and evidence", ""])
    for claim in brief.get("claims", []):
        lines.extend([f"### {claim['id']} — {claim.get('type', 'general')}", "", claim["text"], ""])
        for source_id in claim.get("source_ids", []):
            source = next(s for s in brief.get("sources", []) if s["id"] == source_id)
            lines.append(f"- [{source['publisher']}: {source['title']}]({source['url']}) — accessed {source['accessed_at']}")
        lines.append("")
    lines.extend(["## Sources", ""])
    for source in brief.get("sources", []):
        lines.append(f"- {source['id']}: [{source['title']}]({source['url']}) — {source['publisher']}; type={source['source_type']}; accessed={source['accessed_at']}")
    lines.extend(["", "## Human checks", "", "- [ ] Verify every factual statement against its source.",
                  "- [ ] Check that the source is current and supports the exact wording.",
                  "- [ ] Review financial, legal and platform-policy statements.",
                  "- [ ] Review narration, subtitles, visual context and disclosures.",
                  "- [ ] Run automated video QA and inspect the complete render.", ""])
    (destination / "research-dossier.md").write_text("\n".join(lines), encoding="utf-8")
    if brief.get("drafting_mode") == "deterministic-source-grounded":
        write_editorial_plan(brief, destination)
        beat_lines = ["# Scene-by-scene visual direction", ""]
        for index, beat in enumerate(brief["beats"], 1):
            beat_lines.extend([
                f"## Scene {index}",
                "",
                f"- Claim IDs: {', '.join(beat.get('claim_ids', []))}",
                f"- Estimated duration: {beat.get('estimated_duration_seconds', 'NOT ESTIMATED')} seconds",
                f"- Narration: {beat['narration']}",
                f"- Visual direction: {beat.get('visual_direction', 'No visual direction supplied.')}",
                "",
            ])
        (destination / "visual-directions.md").write_text("\n".join(beat_lines), encoding="utf-8")
    return destination, warnings
