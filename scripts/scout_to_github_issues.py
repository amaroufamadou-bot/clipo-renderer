#!/usr/bin/env python3
"""Turn RSS/Atom scout discoveries into durable GitHub editorial-candidate issues."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from wealth_factory.scout import scout


def candidate_issue_payload(candidate: dict[str, Any]) -> tuple[str, str]:
    title = str(candidate.get("title", "")).strip()
    url = str(candidate.get("url") or candidate.get("source_url") or "").strip()
    if not title or not url.startswith("https://"):
        raise ValueError("Candidate must have a title and HTTPS source URL.")
    issue_title = f"[Topic candidate] {title[:180]}"
    marker = f"<!-- wf-source-url:{url} -->"
    body = "\n".join([
        "## Editorial discovery candidate",
        "",
        "**Status: UNVERIFIED — not approved for scripting or publication.**",
        "",
        f"- Publisher: {candidate.get('publisher', 'Unknown')}",
        f"- Pillar suggestion: {candidate.get('pillar', 'needs-manual-classification')}",
        f"- Discovery score: {candidate.get('score', 0)}/100 (heuristic, not a quality or truth score)",
        f"- Published: {candidate.get('published_at') or 'Date not available'}",
        f"- Source: [{title}]({url})",
        "",
        "### Feed summary",
        "",
        str(candidate.get("summary", "")).strip() or "No summary supplied by the feed.",
        "",
        "### Required review",
        "",
        "- [ ] Open and verify the original source.",
        "- [ ] Confirm recency, reliability and relevance to the channel.",
        "- [ ] Identify a distinct angle and original viewer value.",
        "- [ ] Verify every factual claim against primary or official evidence.",
        "- [ ] Check for overlap with previously published episodes.",
        "",
        "This issue is a discovery record only. It does not generate a script, approve claims, start rendering or authorize publication.",
        "",
        marker,
    ])
    return issue_title, body


def scout_exit_code(result: dict[str, Any]) -> int:
    """Treat a usable partial feed run as success while preserving outage details."""
    successful = int(result.get("successful_feeds", 0) or 0)
    configured = int(result.get("feeds", 0) or 0)
    return 0 if successful > 0 or configured == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Poll configured RSS/Atom feeds and create GitHub candidate issues.")
    parser.add_argument("--config", type=Path, default=ROOT / "config" / "editorial-feeds.json")
    args = parser.parse_args()
    try:
        config = json.loads(args.config.read_text(encoding="utf-8"))
        if not config.get("feeds"):
            print("No feeds configured; scout skipped without network requests.")
            return 0
        with tempfile.TemporaryDirectory(prefix="wf-scout-") as temp:
            result = scout(config, Path(temp) / "scout.sqlite3")
        existing = subprocess.run(
            ["gh", "issue", "list", "--state", "all", "--limit", "1000", "--json", "title,body"],
            check=True, capture_output=True, text=True,
        )
        issues = json.loads(existing.stdout or "[]")
        known_urls = {
            line.split("<!-- wf-source-url:", 1)[1].split("-->", 1)[0].strip()
            for issue in issues for line in str(issue.get("body", "")).splitlines()
            if "<!-- wf-source-url:" in line and "-->" in line
        }
        created = 0
        skipped = 0
        for candidate in result["candidates"]:
            if candidate.get("status") != "candidate":
                skipped += 1
                continue
            url = candidate.get("url") or candidate.get("source_url", "")
            if url in known_urls:
                skipped += 1
                continue
            title, body = candidate_issue_payload(candidate)
            subprocess.run(["gh", "issue", "create", "--title", title, "--body", body],
                           check=True, capture_output=True, text=True)
            known_urls.add(url)
            created += 1
        print(json.dumps({
            "feeds": result["feeds"],
            "successful_feeds": result.get("successful_feeds", 0),
            "partial_source_outage": bool(result["rejected_feeds"]),
            "items_seen": result["items_seen"],
            "new_candidates": result["new_candidates"],
            "issues_created": created,
            "duplicates_or_manual_review_skipped": skipped,
            "rejected_feeds": result["rejected_feeds"],
        }, indent=2))
        return scout_exit_code(result)
    except (OSError, ValueError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
