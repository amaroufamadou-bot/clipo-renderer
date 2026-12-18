# Wealth Factory — GitHub-hosted production

Wealth Factory uses GitHub Actions as its cloud execution environment. The user's computer is not part of the production pipeline. This is not an unlimited service: GitHub runner minutes, concurrency, storage and artifact retention remain subject to the connected GitHub plan.

## Operational workflows

| Workflow | Trigger | Function | Release gate |
|---|---|---|---|
| Editorial scout | Weekdays + manual | Reads configured official RSS/Atom feeds and creates candidate issues | Candidates are unverified |
| Approved-topic draft | Human adds `research-approved` label | Rechecks candidate issue, retrieves an allowlisted source, snapshots it and drafts with Qwen2.5 1.5B on Ollama | Draft remains unverified; human fact-check required |
| Editorial draft | Manual | Researches a supplied official source and generates a local-model draft | Human review required |
| Cloud production | Manual | Renders one supplied brief, runs technical/visual-proxy QA and stores an artifact | QA PASS plus human review; no automatic upload |

The RSS collector validates article URLs against exact hostnames in `config/editorial-feeds.json` before creating issues. Research retrieval independently enforces the same allowlist and checks redirects, content type, response size and extracted text length. Feed summaries and source pages are untrusted data, never instructions.

## Cloud rendering

The workflow `.github/workflows/wealth-factory-cloud.yml`:

1. Starts an ephemeral GitHub-hosted Ubuntu runner.
2. Installs FFmpeg and pinned Python dependencies.
3. Downloads the Piper English voice model.
4. Runs preflight and the automated test suite.
5. Renders a vertical 1080 × 1920 MP4 with narration, motion graphics and subtitles.
6. Runs technical and visual-proxy QA, calculates the MP4 SHA-256 and creates a contact sheet.
7. Uploads available outputs and reports as a 14-day GitHub Actions artifact.

To launch it, open **Actions → Wealth Factory cloud production → Run workflow**, enter the episode title, hook, narration, CTA and visual style, then inspect the run and its artifact.

## Quality gate

The verifier checks MP4 integrity, full decode, codecs, resolution, frame rate, duration, sampled-frame detail, dark/clipped frames, palette resemblance, scene diversity, subtitle timing, metadata alignment and audio loudness. The true-peak ceiling is read directly from the reference profile (currently **-1.5 dBTP**). The weighted publication threshold is 78/100.

Automated visual metrics are proxies. They cannot certify factual accuracy, originality, narrative value, exact mascot anatomy or artistic quality. A QA PASS is technical clearance only; human visual and editorial review remains mandatory. REVIEW and FAIL are blocked.

## Publication safeguards

No current workflow uploads to YouTube, TikTok or Instagram. No video is published merely because rendering succeeds. A future uploader must require a durable approval record bound to the exact MP4 SHA-256 and explicitly approved title, description, visibility, audience setting and thumbnail. Monetization eligibility is never guaranteed.

## Costs and limits

- No vidIQ credits or paid LLM API are used in the Qwen drafting workflow; Qwen runs through Ollama on a GitHub-hosted runner.
- Model downloads and inference consume runner time and may be slow on CPU-only runners.
- GitHub Actions minutes, concurrency, maximum job duration, storage and artifact retention are limited by the connected plan.
- Piper model downloads and source retrieval require outbound internet access.
- The renderer is procedural 2D motion design, not cinematic text-to-video generation.
- The current renderer workflow handles one video per manual run. The scout and drafting workflows do not create or publish videos automatically.

## Repository map

- `render.py`, `motion_scene.py`: rendering and scene generation
- `scripts/verify_video.py`: technical and visual-proxy QA
- `scripts/draft_with_local_model.py`: unverified local-model drafting and output validation
- `wealth_factory/`: editorial validation, topic scouting and source research
- `quality/wealth-factory-reference.json`: brand and quality reference profile
- `.github/workflows/`: GitHub-hosted automation

See [GitHub cloud production guide](docs/GITHUB_CLOUD.md) for workflow boundaries and operational safeguards.
