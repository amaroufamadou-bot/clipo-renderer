#!/usr/bin/env python3
"""Prepare a reviewed GitHub issue for cloud rendering; fail closed on every gate."""
from __future__ import annotations
import argparse, json, re, sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.monetization_preflight import validate_release_policy
from wealth_factory.research import fetch_article, validate_source_url

BRIEF_BLOCK = re.compile(r"<!-- WF_PRODUCTION_BRIEF_START -->(.*?)<!-- WF_PRODUCTION_BRIEF_END -->", re.DOTALL)
SOURCE_MARKER = re.compile(r"<!-- wf-editorial-draft-source:(https://[^\s<>]+) -->")

def prepare(event: Any, config: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    if not isinstance(event, dict) or event.get("action") != "labeled":
        raise ValueError("Only a newly applied production-approved label event is accepted.")
    issue, label = event.get("issue"), event.get("label")
    if not isinstance(issue, dict) or issue.get("state") != "open":
        raise ValueError("Production review issue must remain open.")
    if not isinstance(label, dict) or label.get("name") != "production-approved":
        raise ValueError("The production-approved label is required.")
    issue_title = str(issue.get("title", "")).strip()
    if not issue_title.startswith("Editorial draft review:"):
        raise ValueError("Issue is not a Wealth Factory editorial draft review.")
    body = str(issue.get("body", ""))
    source_match = SOURCE_MARKER.search(body)
    if not source_match:
        raise ValueError("Canonical editorial source marker is missing.")
    allowed_domains = set(config.get("allowed_domains", [])) if isinstance(config, dict) else set()
    source_url = validate_source_url(source_match.group(1), allowed_domains)
    # Verify the submitted snapshot hash against the actual allowlisted HTTPS source.
    # A user-supplied hash alone is not evidence that the source was fetched or reviewed.
    source_snapshot = fetch_article(source_url, allowed_domains)
    if source_snapshot.get("url") != source_url:
        raise ValueError("Source redirected to a different URL; update the canonical source marker and review it again.")
    brief_match = BRIEF_BLOCK.search(body)
    if not brief_match:
        raise ValueError("Add one WF_PRODUCTION_BRIEF_START/END JSON block.")
    try:
        payload = json.loads(brief_match.group(1).strip())
    except json.JSONDecodeError as exc:
        raise ValueError(f"Production brief JSON is invalid: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError("Production brief must be a JSON object.")
    episode, policy = payload.get("episode"), payload.get("policy")
    if not isinstance(episode, dict) or not isinstance(policy, dict):
        raise ValueError("Production brief must contain episode and policy objects.")
    for field in ("title", "hook", "script", "cta"):
        if not isinstance(episode.get(field), str) or not episode[field].strip():
            raise ValueError(f"Episode field '{field}' is required.")
    style = episode.get("style", "editorial")
    if style not in {"navy-gold", "explainer-2d", "editorial", "terminal"}:
        raise ValueError("Episode style is unsupported.")
    word_count = len(re.findall(r"\b[\w’'-]+\b", " ".join(episode[k] for k in ("hook", "script", "cta"))))
    if not 70 <= word_count <= 160:
        raise ValueError(f"Episode package must contain 70-160 words; got {word_count}.")
    source_sha = payload.get("source_sha256")
    if not isinstance(source_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", source_sha):
        raise ValueError("A valid source snapshot SHA-256 is required.")
    if policy.get("source_url") != source_url or policy.get("source_sha256") != source_sha:
        raise ValueError("Policy declaration must bind to the exact source URL and SHA-256.")
    if source_snapshot.get("sha256") != source_sha:
        raise ValueError("Source snapshot SHA-256 does not match the live retrieved source; refresh the research dossier and review again.")
    blockers = validate_release_policy(policy)
    if blockers:
        raise ValueError("Policy preflight blocked production:\n- " + "\n- ".join(blockers))
    episode_output = {k: episode[k].strip() for k in ("title", "hook", "script", "cta")}
    episode_output.update({"style": style, "source_url": source_url, "source_sha256": source_sha})
    policy_output = {
        "status": "DECLARATIONS_COMPLETE_SOURCE_HASH_VERIFIED_HUMAN_REVIEW_STILL_REQUIRED",
        "source_url": source_url, "source_sha256": source_sha,
        "episode_title": episode_output["title"], "issue_number": issue.get("number"),
        "reviewer": policy["fact_check"]["reviewer"],
    }
    return episode_output, policy_output

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--event", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--episode-output", type=Path, required=True)
    parser.add_argument("--policy-output", type=Path, required=True)
    args = parser.parse_args()
    try:
        event = json.loads(args.event.read_text(encoding="utf-8"))
        config = json.loads(args.config.read_text(encoding="utf-8"))
        episode, policy = prepare(event, config)
        for path, value in ((args.episode_output, episode), (args.policy_output, policy)):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": policy["status"], "episode_title": policy["episode_title"],
                          "source_sha256": policy["source_sha256"]}, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"PRODUCTION BLOCKED: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
