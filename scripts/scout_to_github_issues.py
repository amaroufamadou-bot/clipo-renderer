#!/usr/bin/env python3
"""Turn RSS/Atom scout discoveries into durable GitHub editorial-candidate issues."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from wealth_factory.scout import scout


def validate_candidate_source_url(url: str, allowed_domains: set[str]) -> str:
    """Accept only HTTPS article URLs on an exact, configured hostname."""
    if not isinstance(url, str) or not url or any(ord(char) < 32 for char in url):
        raise ValueError("Candidate source URL must be a non-empty, clean HTTPS URL.")
    try:
        parsed = urllib.parse.urlsplit(url)
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Candidate source URL contains an invalid port.") from exc

    hostname = (parsed.hostname or "").lower().rstrip(".")
    normalized_allowlist = {domain.strip().lower().rstrip(".") for domain in allowed_domains}
    if (
        parsed.scheme.lower() != "https"
        or not hostname
        or parsed.username is not None
        or parsed.password is not None
        or port not in (None, 443)
        or hostname not in normalized_allowlist
        or not parsed.path.startswith("/")
    ):
        raise ValueError(
            "Candidate source URL must use HTTPS on port 443, contain no credentials, "
            "and match an exact hostname in config/editorial-feeds.json."
        )
    return url


def candidate_issue_payload(
    candidate: dict[str, Any], allowed_domains: set[str]
) -> tuple[str, str]:
    title = str(candidate.get("title", "")).strip()
    url = str(candidate.get("url") or candidate.get("source_url") or "").strip()
    if not title:
        raise ValueError("Candidate must have a non-empty title.")
    url = validate_candidate_source_url(url, allowed_domains)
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Poll configured RSS/Atom feeds and create GitHub candidate issues.")
    parser.add_argument("--config", type=Path, default=ROOT / "config" / "editorial-feeds.json")
    args = parser.parse_args()
    try:
        config = json.loads(args.config.read_text(encoding="utf-8"))
        if not isinstance(config, dict):
            raise ValueError("Editorial feed config must be a JSON object.")
        raw_domains = config.get("allowed_domains", [])
        if (
            not isinstance(raw_domains, list)
            or not raw_domains
            or not all(isinstance(domain, str) and domain.strip() for domain in raw_domains)
        ):
            raise ValueError("Configure a non-empty allowed_domains array.")
        allowed_domains = {domain.strip().lower().rstrip(".") for domain in raw_domains}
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
        rejected_sources = 0
        for candidate in result["candidates"]:
            if candidate.get("status") != "candidate":
                skipped += 1
                continue
            url = candidate.get("url") or candidate.get("source_url", "")
            try:
                validated_url = validate_candidate_source_url(url, allowed_domains)
            except ValueError:
                rejected_sources += 1
                continue
            if validated_url in known_urls:
                skipped += 1
                continue
            title, body = candidate_issue_payload(candidate, allowed_domains)
            subprocess.run(
                ["gh", "issue", "create", "--title", title, "--body", body],
                check=True, capture_output=True, text=True,
            )
            known_urls.add(validated_url)
            created += 1
        print(json.dumps({
            "feeds": result["feeds"],
            "items_seen": result["items_seen"],
            "new_candidates": result["new_candidates"],
            "issues_created": created,
            "duplicates_or_manual_review_skipped": skipped,
            "rejected_sources_not_on_allowlist": rejected_sources,
            "rejected_feeds": result["rejected_feeds"],
        }, indent=2))
        return 0 if not result["rejected_feeds"] else 1
    except (OSError, ValueError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
