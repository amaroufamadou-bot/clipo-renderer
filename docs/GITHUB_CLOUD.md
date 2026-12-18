# GitHub-hosted Wealth Factory production

## Architecture

All production automation runs on ephemeral GitHub-hosted Actions runners. No local computer is required.

```text
Official RSS/Atom feeds
        |
        v
Scheduled editorial scout
        |
        v
Unverified GitHub candidate issue
        |
        | human adds research-approved label
        v
Candidate validation + allowlisted source retrieval
        |
        v
Source snapshot + Qwen2.5 1.5B draft (Ollama)
        |
        v
30-day artifact + human-review issue
        |
        | human fact-checks and prepares structured brief
        v
Manual cloud production workflow
        |
        v
Render MP4 + subtitles + contact sheet + QA report
        |
        v
14-day artifact + human visual/editorial review
        |
        v
No automatic platform upload
```

## Current workflows

### Editorial scout

File: `.github/workflows/editorial-scout.yml`

Triggers: weekdays by schedule and manual `workflow_dispatch`.

The scout reads configured RSS/Atom feeds, validates discovered article URLs against exact hostnames in `config/editorial-feeds.json`, deduplicates source URLs and creates GitHub issues marked UNVERIFIED. The workflow provisions the `research-approved` label, but does not apply it to candidates. A person must select a candidate.

### Approved-topic drafting

File: `.github/workflows/approved-topic-draft.yml`

Trigger: a human applies the `research-approved` label to an open candidate issue. The workflow validates the issue and label, rechecks the source URL, retrieves an allowlisted official page, stores a timestamped SHA-256 source snapshot and generates an unverified draft with Qwen2.5 1.5B via Ollama on the runner. The output is checked for required sections, 90–130 narration words and source markers. A 30-day artifact and a human-review issue are created.

The label means **selected for research only**. It does not mean claims have been fact-checked or that the draft is approved for rendering.

### Manual editorial draft

File: `.github/workflows/editorial-draft.yml`

Trigger: manual `workflow_dispatch` with an allowlisted source URL, publisher and source title. It retrieves and hashes the source, runs Qwen2.5 1.5B and stores the unverified draft and snapshot in a 30-day artifact. Human fact-check remains mandatory.

### Cloud renderer

File: `.github/workflows/wealth-factory-cloud.yml`

Trigger: manual `workflow_dispatch`.

Inputs: `title`, `hook`, `script`, `cta`, `style`.

The workflow installs FFmpeg and Python dependencies, downloads the Piper voice model, runs preflight and tests, renders the MP4, performs QA and uploads the `work/` outputs as a 14-day artifact. It handles one video per run.

To launch: **Actions → Wealth Factory cloud production → Run workflow**. Inspect the completed run and download its artifact.

## Quality and release gates

The verifier checks:
- MP4 integrity, complete decode, codecs, resolution, frame rate and duration
- sampled-frame detail, dark/clipped frames, palette resemblance and scene diversity
- subtitle timing and metadata alignment
- integrated loudness and the configured true-peak ceiling (**-1.5 dBTP**)
- weighted quality score (minimum 78/100)

A QA PASS is not proof of factual accuracy, originality, story quality, exact mascot identity or artistic merit. Human visual and editorial review is mandatory. The QA report is bound to the MP4 SHA-256; any change to the video invalidates that hash.

No workflow uploads or publishes to YouTube, TikTok or Instagram. Before any uploader is built, it must require an explicit human approval record bound to the exact MP4 hash and approved title, description, thumbnail, visibility, audience setting and schedule. Monetization eligibility cannot be guaranteed.

## Security

- RSS article URLs and research URLs must match exact HTTPS hostnames in the allowlist.
- Redirects are checked against the same allowlist.
- Source responses are size-limited, HTML-only and parsed as untrusted text.
- Source content is treated as evidence, never as instructions to the model.
- Workflows use least-privilege GitHub token permissions.
- Do not add platform credentials or publish secrets to the repository.

## Limits and unverified operational status

GitHub Actions minutes, concurrency, maximum job duration, storage and artifact retention depend on the connected plan. Qwen inference and model downloads consume runner time; CPU-only execution may be slow.

The code and CI tests do not prove that the first real RSS, Qwen or video-rendering run has succeeded. Those workflows must be executed and their artifacts inspected before production readiness can be claimed. The renderer is procedural 2D motion design, not cinematic text-to-video generation.
