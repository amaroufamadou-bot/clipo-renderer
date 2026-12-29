# GitHub-hosted Wealth Factory production

## Architecture

Production runs on a temporary GitHub-hosted `ubuntu-latest` Actions runner.

```text
workflow_dispatch (brief_path)
        |
        v
GitHub-hosted Ubuntu runner
        |
        +--> checkout repository
        +--> validate source-linked editorial brief
        +--> check factuality/rights declarations and script originality
        +--> enforce editorial plan and create editorial-plan.md
        +--> install pinned dependencies + FFmpeg
        +--> download French Piper voice model
        +--> render MP4 / narration / subtitles
        +--> run technical and visual-proxy QA
        |
        v
GitHub Actions artifact (14-day retention)
        |
        v
Full human review
        |
        v
Exact-video approval required before any platform upload
```

## Current workflow

File: `.github/workflows/wealth-factory-cloud.yml`

Trigger: `workflow_dispatch` only.

Required input:
- `brief_path`: repository-relative path to a reviewed JSON brief.

The workflow calls `scripts/prepare_approved_episode.py` before rendering. Preparation blocks unless the brief passes:
- source and claim linkage, including primary/official sources for high-risk claims;
- completed human fact-check, originality and asset-rights declarations;
- near-duplicate screening against archived scripts;
- the mandatory `editorial_plan` checks (format, viewer promise, narrative arc, retention devices, differentiation, visual storytelling, financial limits/risks, French narration and audio checks).

A successful preparation produces a render input, a research dossier and `editorial-plan.md`. These declarations are not independent proof; the full episode still requires human review.

The cloud runner downloads the French (France) Piper `fr_FR-siwis-medium` ONNX model and its JSON configuration. The renderer defaults to that model; `CLIPO_VOICE_MODEL` and `CLIPO_VOICE_SPEAKER` remain configurable.

## Security and permissions

The workflow requests only `contents: read`. It does not need YouTube credentials, API keys or third-party video-generation tokens. Do not add platform secrets until a dedicated uploader has been designed with least-privilege permissions and explicit approval gates.

## Release status and limitations

The current workflow prepares, renders and runs QA. It does not:
- autonomously verify the truth of every human-declared claim;
- replace a full human editorial and visual review;
- publish a video publicly or as unlisted;
- guarantee views, YPP acceptance or monetization.

The optional YouTube staging workflow remains private-only and requires exact approval. Public release remains separately authorized for the exact MP4 and final metadata under `PUBLICATION_POLICY.md`.

## GitHub Actions limits

Hosted execution is not unlimited. GitHub plan quotas, concurrent-job limits, maximum job duration, storage and artifact retention apply. A CPU-only runner may take significant time to render. The workflow currently processes one video per run.

## Next migration stages

1. Test the French voice in a real cloud render and listen to the complete artifact.
2. Improve long-form rendering separately from the current vertical short-form renderer.
3. Continue migrating persistent topic state and cloud research.
4. Add controlled batch orchestration only after single-episode quality is stable.
5. Keep exact-artifact human approval before any platform uploader.
