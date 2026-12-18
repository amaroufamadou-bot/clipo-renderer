#!/usr/bin/env python3
"""Create one durable review issue for a local-model draft, deduplicated by source URL."""
from __future__ import annotations
import argparse, json, subprocess, sys
from pathlib import Path

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--run-url", required=True)
    args = parser.parse_args()
    try:
        candidate = json.loads(args.candidate.read_text(encoding="utf-8"))
        url = candidate["source_url"]
        marker = f"<!-- wf-editorial-draft-source:{url} -->"
        existing = subprocess.run(
            ["gh", "issue", "list", "--state", "all", "--limit", "1000", "--json", "body"],
            check=True, capture_output=True, text=True,
        )
        issues = json.loads(existing.stdout or "[]")
        if any(marker in str(issue.get("body", "")) for issue in issues):
            print("A draft review issue already exists for this source; duplicate suppressed.")
            return 0
        title = candidate["source_title"]
        body = "\n".join([
            "## Wealth Factory — local-model editorial draft", "",
            "- Status: UNVERIFIED — NOT FACT-CHECKED, NOT RENDERABLE, NOT PUBLISHABLE",
            f"- Publisher: {candidate['publisher']}", f"- Source: {url}",
            f"- Candidate issue: #{candidate['candidate_issue_number']} ({candidate['candidate_issue_url']})",
            "- Model: Qwen2.5 1.5B via Ollama on a GitHub-hosted runner", "",
            "Download the source snapshot and AI-generated draft from the linked workflow artifact.",
            f"[Open workflow run]({args.run_url})", "", "### Required before production",
            "- [ ] Open the original source and confirm its content and date.",
            "- [ ] Verify every factual sentence against the original source.",
            "- [ ] Remove unsupported claims and any invented details.",
            "- [ ] Add original analysis, demonstration or examples with clear viewer value.",
            "- [ ] Build a structured brief with claim IDs and source mappings.",
            "- [ ] Obtain human fact-check approval before rendering.", "",
            "Model-generated source markers are pointers, not evidence. This issue does not authorize rendering or publication.",
            "", marker,
        ])
        result = subprocess.run(
            ["gh", "issue", "create", "--title", f"Editorial draft review: {title[:150]}", "--body", body],
            check=True, capture_output=True, text=True,
        )
        print(result.stdout.strip() or "Human review issue created.")
        return 0
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        print(f"REVIEW HANDOFF FAILED: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
