# Wealth Factory — GitHub-first operations

## What is automated

The workflow .github/workflows/wealth-factory-autonomous.yml runs on GitHub-hosted infrastructure. No local computer, local database or local installation is required from the owner to compile and render an episode.

1. A source-linked editorial brief is committed under the repository (recommended: episodes/inbox/).
2. The operator dispatches the workflow with the next published-video number and the creative mode.
3. The compiler validates the brief and enforces the cadence. Experimental episodes must explain the changed convention and the distinctive value for viewers.
4. GitHub Actions installs FFmpeg and Python dependencies, downloads the Piper voice model into the ephemeral runner, compiles the episode, renders it and runs technical QA.
5. The MP4, subtitles, contact sheet, source dossier and QA report are uploaded as a 30-day artifact.
6. Only after technical QA PASS, the workflow creates a GitHub issue for human fact-check and full-video review.

## Scheduled topic discovery\n\nThe workflow .github/workflows/editorial-scout.yml runs on weekdays and can also be started manually. It reads config/editorial-feeds.json, fetches only HTTPS feeds from explicitly allowlisted domains, and creates persistent GitHub issues for new candidates. Existing issue source markers prevent repeat submissions. The default feed list is intentionally empty: no network requests are made until an owner adds approved feed URLs under the allowlisted domains. Feed scores are heuristic and all candidates remain unverified.\n\n## What is deliberately not automatic

- The RSS scout only discovers candidates; it does not prove a claim or create a trustworthy finished script.
- A structured brief must contain source-to-claim links. Financial, legal, statistical and platform-policy claims need primary or official sources.
- A technical PASS does not prove originality, factual accuracy, mascot consistency, viewer value or monetization eligibility.
- No video is automatically uploaded or made public. Human fact-check, full playback, release approval and explicit YouTube metadata are still required.
- The cadence is assigned automatically from config/video-cadence.json. Its published_video_count must be updated only after a confirmed YouTube publication; drafts and failed renders do not increment it. Until a YouTube analytics integration is configured, this counter is a small manual reconciliation step.

## Dispatch

Open Actions → Wealth Factory autonomous cloud episode → Run workflow. Supply:
- a repository path to a source-linked JSON brief;
- the next video number, counting only confirmed published videos;
- the creative mode required by the cadence.

A wrong mode or an experimental brief without both experiment_note and distinctive_value is blocked before rendering.

## Infrastructure limits and secrets

GitHub-hosted runners are ephemeral and subject to GitHub Actions minutes, storage and artifact-retention limits. This design removes dependence on the owner's computer; it does not create unlimited compute.

YouTube publishing is not enabled by this workflow. Enabling it requires a properly configured YouTube Data API OAuth application and protected GitHub environment/secrets. Credentials must never be committed to the repository. Public publishing must remain gated by explicit per-video metadata approval and the release record.

No paid vidIQ generation credits are used by this workflow. FFmpeg, Python and Piper are used for rendering and speech synthesis.
