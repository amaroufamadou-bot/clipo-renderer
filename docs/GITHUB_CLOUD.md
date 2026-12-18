# GitHub-hosted Wealth Factory production

## Architecture

Production runs on a GitHub-hosted `ubuntu-latest` Actions runner. The runner is temporary and isolated from the user's phone and computer.

```text
GitHub Actions workflow_dispatch
        |
        v
GitHub-hosted Ubuntu runner
        |
        +--> checkout repository
        +--> install FFmpeg / Python dependencies
        +--> download Piper model into temporary workspace
        +--> accept episode brief as workflow inputs
        +--> preflight + tests
        +--> render MP4 / narration / subtitles
        +--> run QA and calculate MP4 SHA-256
        |
        v
GitHub Actions artifact (14-day retention)
        |
        v
Human review outside the production runner
        |
        v
Future cloud approval + platform upload workflow
```

## Current workflow

File: `.github/workflows/wealth-factory-cloud.yml`

Trigger: `workflow_dispatch` only.

Required inputs:
- `title`
- `hook`
- `script`
- `cta`
- `style`

The workflow installs dependencies on GitHub, downloads the Piper voice model, writes the input JSON from workflow parameters, runs the existing preflight and render/QA runner, and uploads `work/` as an artifact even when the render step fails. This preserves partial logs and QA outputs for debugging.

Artifact retention is 14 days. Download the artifact from the completed workflow run. The temporary runner is destroyed after the job; no generated media is stored on the user's computer.

## Security and permissions

The workflow requests only `contents: read`. It does not need repository write permissions, YouTube credentials, API keys, or third-party video-generation tokens. Do not add platform secrets until a dedicated uploader has been designed with least-privilege permissions and explicit approval gates.

The episode input is passed through environment variables and serialized with Python JSON encoding; it is not interpolated into shell source.

## Release status and limitations

The current workflow performs rendering and technical QA only. It does not:
- autonomously research or verify every factual claim
- choose or approve editorial topics
- create a persistent cross-run topic database
- perform a complete AI visual review of mascot/story quality
- record a durable human approval bound to the exact artifact
- upload or publish to YouTube, TikTok or Instagram
- guarantee YouTube monetization eligibility

The current `scripts/run_local.py` name and internal path conventions are legacy names. When invoked by this workflow, they execute inside the GitHub-hosted runner, not on the user's device. A later cleanup should rename the runner and move its output paths to an explicit cloud workspace without changing QA behavior.

## GitHub Actions limits

This is hosted execution, not unlimited execution. GitHub plan quotas, concurrent-job limits, maximum job duration, storage and artifact retention apply. A CPU-only runner may take significant time to render. The workflow currently processes one video per run; no high-volume schedule is enabled.

## Next migration stages

1. **Cloud renderer validation:** run this workflow on GitHub and inspect the first real artifact; fix any runner-only defects.
2. **Persistent editorial state:** migrate SQLite topics/candidates to GitHub-native durable records (for example, reviewed JSON committed to the repository or GitHub Issues), with explicit approval transitions.
3. **Cloud research:** schedule allowlisted RSS discovery and source-linked research; preserve source URLs and evidence in run artifacts and persistent records.
4. **Cloud batch orchestration:** queue approved briefs and render sequentially or with a strict concurrency limit.
5. **Cloud approval gate:** require a human approval record containing reviewer, timestamp, approved metadata and the exact MP4 SHA-256.
6. **Platform uploader:** only after QA PASS and explicit approval, use official platform APIs with narrowly scoped secrets and verify upload completion.

Do not describe later stages as operational until they have been implemented and tested on GitHub.
