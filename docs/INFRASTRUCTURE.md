# Wealth Factory — Local-first infrastructure

This repository is the production engine, not a hosted SaaS dependency. The operational toolkit in `wealth_factory/ops.py` uses Python's standard library and runs locally.

## System map

1. **Editorial control** — `config/editorial-pillars.json` defines the six content pillars and editorial guardrails. `topic-add` stores ideas in SQLite and rejects exact or near-duplicate angles.
2. **Research and fact-checking** — structured briefs map each factual claim to source IDs. Numeric, financial and legal claims require primary/official evidence; platform-policy claims require the platform's own source. The validator rejects missing or invalid evidence links. It cannot prove that a page truly supports a claim: a human fact-check remains mandatory.
3. **Production preflight** — `scripts/preflight.py` checks Python, FFmpeg/FFprobe, Pillow, Piper, local voice-model files, fonts and free disk space before rendering. The existing local renderer, FFmpeg and local Piper TTS model create videos without per-video generation credits. Keep source scripts, subtitles, project files and render logs beside each episode.
4. **Asset rights** — `asset-audit` checks that each referenced local file exists and that the manifest supplies an HTTPS source, creator, license, commercial-use permission and attribution. A PASS validates file presence and declared metadata; it does not independently prove ownership or license authenticity.
5. **Automated QA** — `scripts/verify_video.py` must return PASS. REVIEW and FAIL block release.
6. **Human review** — inspect the complete MP4, audio, subtitles, factual claims, mascot consistency, pacing and contact sheet. Create a hash-bound JSON review record after full playback and contact-sheet inspection.
7. **Release gate** — `release-check` validates the MP4, QA report, human review and explicit platform metadata. It only reports readiness for a manual upload; the queue records a planned slot and never uploads.
8. **Distribution queue** — `queue-add` validates the complete release gate and schedules an item for manual upload. The local queue supports YouTube Shorts, TikTok, Instagram Reels, Facebook Reels and LinkedIn identifiers, but it does not call any platform API. Use official platform APIs or native upload tools, respecting quotas, policies and disclosure rules. No bypassing rate limits, bot detection or platform restrictions.
9. **Analytics** — export the channel's CSV from YouTube Studio and run the local summary command. Keep raw exports locally and review results by topic, format and retention before changing the editorial plan.

## Editorial topic scout

The local RSS/Atom scout can poll publisher feeds without AI-video credits or a hosted generation service. Configure `config/editorial-feeds.json` using the example file, explicitly allowlist each HTTPS publisher domain, and add feed URLs with a publisher label. The scout rejects non-HTTPS and non-allowlisted URLs, rejects redirects outside the allowlist, limits feed downloads to 2 MB, and stores candidate records in SQLite.

```bash
python scripts/scout_topics.py --config config/editorial-feeds.json
```

Candidates are ranked using transparent keyword relevance and publication recency, then deduplicated against the editorial backlog and previous candidates. This is a discovery aid, not a trend oracle or fact-checker: it does not prove demand, validate claims, or approve scripts. Every candidate requires human selection and source verification before production. No feed is fetched until the owner configures an allowlisted domain and URL.

## Commands

```bash
# Check whether this computer is ready for local rendering
python scripts/preflight.py
python scripts/scout_topics.py --config config/editorial-feeds.json

# Validate an evidence-linked brief and build renderer input + research dossier
python scripts/build_episode.py --brief examples/editorial-brief.example.json
```


```bash
# Validate a sourced brief and create renderer input, narration and evidence dossier
python scripts/build_episode.py --brief examples/editorial-brief.example.json
```

The compiler writes a draft under `work/<episode_id>/`. A pending human fact-check is surfaced as a warning, and the package remains ineligible for publication. The release gate also requires the QA report and human-review record to carry the SHA-256 hash of the exact MP4; changing the video invalidates both approvals.

```bash
# Add an idea (near-duplicate detection is local)
python -m wealth_factory.ops topic-add --title "A clear episode title" --angle "A distinct and useful editorial angle" --pillar income-skills

# Audit an asset-rights manifest
python -m wealth_factory.ops asset-audit config/assets-manifest.example.json

# Queue a fully reviewed release for manual upload (timezone required)
python -m wealth_factory.ops queue-add --episode-id skills-2027 --platform youtube-shorts --planned-at 2026-12-20T09:00:00+01:00 --video work/episode/final.mp4 --qa work/episode/qa-report.json --human-review work/episode/human-review.json --metadata work/episode/platform-metadata.json
python -m wealth_factory.ops queue-list

# Summarize a YouTube Studio CSV export
python -m wealth_factory.ops analytics path/to/youtube-export.csv

# Check a release (does not publish)
python -m wealth_factory.ops release-check --video work/episode/final.mp4 --qa work/episode/qa-report.json --human-review work/episode/human-review.json --metadata work/episode/platform-metadata.json
```

## Release record examples

Human review JSON (normally generated by `scripts/approve_release.py` after explicit confirmation):

```json
{
  "approved": true,
  "reviewer": "Owner",
  "reviewed_at": "2026-12-18T12:00:00Z",
  "video_sha256": "REPLACE_WITH_SHA256_OF_THE_EXACT_MP4",
  "notes": "Full video, audio, captions, factual claims and contact sheet reviewed."
}
```

Platform metadata JSON (visibility and audience flag must be explicitly chosen):

```json
{
  "title": "Five Skills That Can Make You Money in 2027",
  "description": "Practical, realistic ways to build valuable skills.",
  "visibility": "private",
  "made_for_kids": false,
  "thumbnail": "work/episode/thumbnail.jpg"
}
```

## Operating principles

- No automatic public upload. A technical PASS is not human approval.
- Never store API keys, passwords, OAuth refresh tokens or personal data in Git.
- Do not use an asset unless commercial-use rights are documented and attribution is included where required.
- Do not publish mass-produced near-identical videos. Every episode needs a distinct angle, substantive value and fact-check.
- Do not promise monetization or guaranteed income. Platform eligibility and enforcement remain outside this repository's control.
- The system can automate repeatable work, not eliminate platform rules, quotas, legal duties or the need for human judgment.
