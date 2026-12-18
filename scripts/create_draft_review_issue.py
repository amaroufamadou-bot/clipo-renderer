#!/usr/bin/env python3
"""Create a source-bound editorial review issue with a prefilled production brief."""
from __future__ import annotations
import argparse, json, subprocess, sys
from pathlib import Path
from scripts.draft_with_local_model import validate_draft_output

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--draft", type=Path, required=True)
    parser.add_argument("--run-url", required=True)
    args = parser.parse_args()
    try:
        candidate = json.loads(args.candidate.read_text(encoding="utf-8"))
        source_package = json.loads(args.source.read_text(encoding="utf-8"))
        draft_text = args.draft.read_text(encoding="utf-8")
        source = source_package["source"]
        url, source_sha = source["url"], source["sha256"]
        if source_package.get("status") != "UNVERIFIED_SOURCE_SNAPSHOT":
            raise ValueError("Source snapshot is not in the expected unverified state.")
        if not isinstance(source_sha, str) or len(source_sha) != 64:
            raise ValueError("Source snapshot SHA-256 is missing.")
        model_output = draft_text.split("## Model output", 1)[-1]
        parsed = validate_draft_output(model_output)
        marker = f"<!-- wf-editorial-draft-source:{url} -->"
        existing = subprocess.run(
            ["gh", "issue", "list", "--state", "all", "--limit", "1000", "--json", "body"],
            check=True, capture_output=True, text=True,
        )
        issues = json.loads(existing.stdout or "[]")
        if any(marker in str(issue.get("body", "")) for issue in issues):
            print("A draft review issue already exists for this source; duplicate suppressed.")
            return 0
        production_brief = {
            "source_sha256": source_sha,
            "episode": {
                "title": parsed["TITLE"], "hook": parsed["HOOK"],
                "script": parsed["NARRATION"], "cta": parsed["CTA"],
                "style": "editorial",
            },
            "policy": {
                "source_url": url, "source_sha256": source_sha,
                "fact_check": {"status": "pending", "reviewer": "", "reviewed_at": "", "claims_verified": False},
                "originality_review": {
                    "reviewer": "", "reviewed_at": "", "original_angle": "",
                    "viewer_value": "", "transformation_notes": "",
                    "checked_against_published_videos": False,
                },
                "asset_rights": [],
                "rights_review": {"status": "pending", "reviewer": "", "reviewed_at": "", "all_assets_cleared": False},
            },
        }
        body = "\n".join([
            "## Wealth Factory — automated draft and review handoff", "",
            "- Status: UNVERIFIED — NOT FACT-CHECKED, NOT RENDERABLE, NOT PUBLISHABLE",
            f"- Publisher: {candidate['publisher']}", f"- Source: {url}",
            f"- Source SHA-256: {source_sha}",
            f"- Candidate issue: #{candidate['candidate_issue_number']} ({candidate['candidate_issue_url']})",
            "- Model: Qwen2.5 1.5B via Ollama on a GitHub-hosted runner", "",
            f"[Open workflow run]({args.run_url})", "",
            "### Automated production path",
            "The draft fields below are prefilled. Edit them after checking the original source.",
            "When the source, factual claims, originality and every asset right have genuinely been checked, complete the policy fields. Then add the production-approved label to trigger cloud rendering and technical QA.",
            "The label is a human attestation, not a guarantee of monetization. Final full-video visual review and upload approval remain mandatory.", "",
            "### Required checks before production",
            "- [ ] Open the original source and verify its content and date.",
            "- [ ] Verify every factual sentence against the original source; remove unsupported claims.",
            "- [ ] Add original explanation, examples or demonstration that materially improves viewer value.",
            "- [ ] Compare the episode with published videos to avoid interchangeable formats.",
            "- [ ] Document every visual, voice, music and sound asset with commercial-use rights.",
            "- [ ] Complete the structured policy block below honestly.", "",
            "<!-- WF_PRODUCTION_BRIEF_START -->",
            json.dumps(production_brief, ensure_ascii=False, indent=2),
            "<!-- WF_PRODUCTION_BRIEF_END -->", "",
            "Do not apply production-approved until every declaration is true and the source SHA-256 still matches.",
            marker,
        ])
        result = subprocess.run(
            ["gh", "issue", "create", "--title", f"Editorial draft review: {candidate['source_title'][:140]}", "--body", body],
            check=True, capture_output=True, text=True,
        )
        print(result.stdout.strip() or "Review issue created.")
        return 0
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        print(f"REVIEW HANDOFF FAILED: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
