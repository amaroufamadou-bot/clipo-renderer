#!/usr/bin/env python3
"""Turn a human-approved GitHub topic candidate issue into a safe research input."""
from __future__ import annotations
import argparse, json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from wealth_factory.research import validate_source_url

def prepare(event: dict, config: dict) -> dict:
    if event.get("action") != "labeled":
        raise ValueError("Only a newly applied label event is accepted.")
    issue, label = event.get("issue"), event.get("label", {})
    if not isinstance(issue, dict) or issue.get("state") != "open":
        raise ValueError("Candidate issue must still be open.")
    if label.get("name") != "research-approved":
        raise ValueError("The research-approved label is required.")
    title = str(issue.get("title", "")).strip()
    prefix = "[Topic candidate]"
    if not title.startswith(prefix):
        raise ValueError("Issue is not a Wealth Factory topic candidate.")
    body = str(issue.get("body", ""))
    match = re.search(r"<!-- wf-source-url:(https://[^\s<>]+) -->", body)
    if not match:
        raise ValueError("Candidate issue has no canonical source URL marker.")
    url = validate_source_url(match.group(1), set(config.get("allowed_domains", [])))
    publisher_match = re.search(r"^- Publisher:\s*(.+)$", body, re.MULTILINE)
    publisher = publisher_match.group(1).strip() if publisher_match else ""
    if not publisher or publisher.lower() == "unknown":
        raise ValueError("Publisher is missing; candidate must be corrected before research.")
    return {
        "source_url": url, "publisher": publisher,
        "source_title": title[len(prefix):].strip(" —:-"),
        "candidate_issue_number": issue.get("number"),
        "candidate_issue_url": issue.get("html_url"),
        "status": "HUMAN_SELECTED_FOR_RESEARCH",
    }

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--event", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        event = json.loads(args.event.read_text(encoding="utf-8"))
        config = json.loads(args.config.read_text(encoding="utf-8"))
        result = prepare(event, config)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({k: v for k, v in result.items() if k != "source_url"}, indent=2))
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"CANDIDATE BLOCKED: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
