# Clipo Renderer — Wealth Factory

A self-hostable renderer for original Wealth Factory short-form videos. The project includes procedural 2D animation, English Piper narration, FFmpeg editing, subtitles, and a mandatory automated quality gate.

## Independence first

**The local production path is the primary option.** It does not require vidIQ, paid video-generation credits, GitHub Actions, Vercel, or a third-party video-generation provider. Once Python dependencies, FFmpeg and the Piper voice model are installed, rendering happens on hardware you control.

Start with the complete [self-hosted production guide](docs/SELF_HOSTED.md).

Quick start after one-time setup:

```bash
python scripts/run_local.py --input examples/wealth-factory-skills-2027.json
```

The runner:
1. Checks local prerequisites and the voice model.
2. Runs the Python test suite.
3. Renders the video locally.
4. Runs `scripts/verify_video.py`.
5. Blocks a failed or review-status video.
6. Stops after technical PASS and requires a separate approval command after a full human review.

The render command never approves its own output. Watch the complete MP4 and inspect its contact sheet, then run the separate approval command:

```bash
python scripts/approve_release.py --work-dir work/five-skills-that-can-make-you-money-in-2027 --confirm-human-review --reviewer "Your name"
```

This creates a local release package only. It does not upload or publish to any social platform. For sequential local batches, use `python scripts/run_batch.py --input-dir episodes`; every output still requires separate human review and approval.

## Output format

- Vertical 1080 × 1920 MP4, 30 fps, H.264 + AAC at 48 kHz
- English neural narration using Piper `en_US-lessac-medium`
- Procedural 2D animated scenes and original motion graphics
- Phrase-level animated subtitles
- Voice mastering and original generated instrumental bed
- JSON metadata, source credits, QA report and contact sheet

This is procedural 2D motion design, not cinematic AI-generated footage. The renderer does not guarantee that each generated scene perfectly matches the brand mascot or story.

## Wealth Factory quality gate

Every video must pass `scripts/verify_video.py` before it can enter the local release package.

- Benchmark: `quality/wealth-factory-reference.json`
- Technical checks: codecs, resolution, frame rate, duration, audio/video streams and full-file decode
- Visual proxies: dark/clipped frames, image detail, palette resemblance, scene diversity and subtitle-area activity
- Audio checks: loudness and true-peak measurements when available
- Subtitle timing and metadata checks
- Weighted score out of 100; publication threshold is 78
- PASS only is accepted. REVIEW and FAIL are blocked.

**Important:** image statistics cannot certify factual accuracy, originality, exact mascot anatomy, story relevance, or artistic quality. The report flags that human visual review is required. A QA PASS is not a YouTube monetization guarantee.

## Optional GitHub Actions

The existing GitHub Actions workflows can still be used as a convenience runner. They are optional and subject to GitHub plan quotas, concurrency and retention limits. They are not unlimited infrastructure and are not required for local production.

## Requirements

- Python 3.11
- FFmpeg and FFprobe
- Pillow and Piper dependencies from `requirements.txt`
- Piper English voice model files installed locally (see `docs/SELF_HOSTED.md`)
- DejaVu Sans or Arial regular + bold fonts (Windows, Linux and macOS paths are detected; see the self-hosted guide)

## Licensing and assets

Review the Piper voice model card and license before redistribution. Keep model weights, credentials and private assets out of the public repository. Use only original or appropriately licensed assets and retain required attributions.

## Publishing

The renderer prepares and verifies local video packages; it does not autonomously publish to YouTube, TikTok, Instagram or other networks. Each platform has its own official API access, account permissions, upload limits and policy requirements. Upload must remain a separate explicit step after QA and metadata review.

## Local operations infrastructure

The `wealth_factory` package adds a no-subscription operating layer for editorial planning, duplicate-topic detection, evidence-linked research briefs, RSS/Atom topic discovery, asset-rights checks, local preflight, release validation and channel analytics. See [the infrastructure guide](docs/INFRASTRUCTURE.md).

```bash
python scripts/preflight.py
python scripts/scout_topics.py --config config/editorial-feeds.json
python scripts/build_episode.py --brief examples/editorial-brief.example.json
python -m wealth_factory.ops topic-add --title "A clear episode title" --angle "A distinct and useful editorial angle" --pillar income-skills
python -m wealth_factory.ops asset-audit config/assets-manifest.example.json
python -m wealth_factory.ops queue-list
python -m wealth_factory.ops analytics path/to/youtube-export.csv
python -m wealth_factory.ops release-check --video work/episode/final.mp4 --qa work/episode/qa-report.json --human-review work/episode/human-review.json --metadata work/episode/platform-metadata.json
```

These commands run locally with the Python standard library. The release checker is a gate, not an uploader; a human still performs the final platform upload.
