# Wealth Factory — GitHub-hosted video production

Wealth Factory is being migrated to a GitHub-first operating model. Production jobs run on **GitHub-hosted Actions runners**; your computer is not part of the production pipeline.

## Cloud production

The workflow `.github/workflows/wealth-factory-cloud.yml` accepts a video title, hook, narration script, call to action and visual style. It then:

1. Checks out this repository on a temporary GitHub-hosted Ubuntu runner.
2. Installs FFmpeg, fonts and the pinned Python dependencies.
3. Downloads the Piper English voice model to the temporary runner.
4. Runs the preflight and automated test suite.
5. Renders a vertical 1080 × 1920 MP4 with narration, motion graphics and subtitles.
6. Runs the mandatory technical and visual-proxy QA checks.
7. Uploads the MP4, subtitles, contact sheet, metadata and QA report as a GitHub Actions artifact.

No Python, FFmpeg, voice model or renderer installation is required on your computer. The runner is ephemeral; the artifact is the retained output. Artifacts are currently retained for 14 days.

### Run a cloud production

After the cloud workflow is available on the repository's default branch:

1. Open the repository's **Actions** tab.
2. Select **Wealth Factory cloud production**.
3. Select **Run workflow**.
4. Enter the title, hook, narration script and CTA; choose a visual style.
5. Open the completed run and download its artifact.

The workflow is intentionally manual at this stage. It does not invent a script, approve its own factual research, or publish a video automatically.

## Quality gate

The current verifier checks:

- MP4 integrity, full-file decode, codecs, resolution, frame rate and duration
- sampled-frame detail, dark/clipped frames, palette resemblance and scene diversity
- subtitle timing and metadata alignment
- audio loudness and true-peak proxies when measurable
- a weighted score with a minimum publication threshold of 78/100

A technical PASS is not proof of factual accuracy, originality, correct mascot anatomy, editorial value or artistic quality. Human review remains mandatory. REVIEW and FAIL outputs are blocked from release.

## Publication safeguards

Wealth Factory may research, draft, render, run QA and store review candidates without per-video permission. A successful render is never permission to publish. Candidate GitHub Releases remain drafts, and review-ready videos are marked **NOT PUBLISHED — HUMAN REVIEW REQUIRED**.

The optional YouTube workflow is private staging only. It requires the `youtube-private-approved` label from the account configured in `WEALTH_FACTORY_APPROVER`, and the uploader hard-codes and verifies private visibility. This does not authorize public or unlisted publication. No public-publication workflow exists; public release requires separate explicit approval for the exact MP4 and final metadata.

See [PUBLICATION_POLICY.md](PUBLICATION_POLICY.md) for the mandatory repository-wide rule and regression tests.

## Costs and limits

- No vidIQ or paid AI-video generation credits are used by this renderer.
- GitHub-hosted runners are not unlimited: execution time, concurrency, storage and artifact retention are subject to the repository's GitHub plan and Actions usage limits.
- Piper model downloads and Wikimedia Commons image lookups require outbound internet access during a run.
- The current renderer is procedural 2D motion design, not cinematic text-to-video generation.
- The first cloud workflow is a single-video manual job. Automated editorial discovery, persistent topic state, scheduled batch production and platform publishing are not yet migrated.

## Repository structure

- `render.py`, `motion_scene.py`: video rendering and scene generation
- `scripts/verify_video.py`: technical and visual-proxy QA
- `wealth_factory/`: editorial validation, topic scouting and operating logic
- `quality/wealth-factory-reference.json`: brand/quality reference profile
- `.github/workflows/`: GitHub-hosted automation

See [GitHub cloud production guide](docs/GITHUB_CLOUD.md) for the current cloud workflow and migration boundaries. The older [local fallback guide](docs/SELF_HOSTED.md) is not part of the production path.
