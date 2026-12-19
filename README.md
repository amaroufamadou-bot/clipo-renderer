# Clipo Renderer

Cloud-only renderer for original English finance and entrepreneurship videos. It uses GitHub Actions, FFmpeg, Pillow and the open-source Piper English voice model. No local rendering, paid generation API, API key or secret is required.

## Output

- Vertical 1080 × 1920 MP4, 30 fps, H.264 + AAC at 48 kHz
- English neural narration using Kokoro-82M ONNX, American male voice `am_michael`, at a slightly slower native speaking rate
- Premium editorial 2D animation with cinematic depth staging, a consistent recurring mascot, expressive acting and topic-specific animated scenes
- Business-story scenes for local storefronts, responsive websites, client presentations and proposals
- Faster visual beats, eight environment treatments, five business-story compositions, layered lighting, contact shadows and camera push/pull/lateral movement
- Animated subtitle timing and scene-by-scene visual pacing
- Three-to-five-word timed SRT captions, transparent lower-third subtitles and on-screen scene text
- Three-beat camera language: push-in, pull-out and lateral drift, alternating by scene
- Voice mastering: rumble removal, EQ, compression, peak limiting and loudness normalization
- JSON metadata and downloadable Actions artifact (1-day retention)

## Run a render

1. Open the **Actions** tab.
2. Select **Render Clipo video** and click **Run workflow**.
3. Enter a title, hook, script and CTA. Use at least 30 words total; 35–50 spoken words is a practical target for a 30–45 second short.
4. Choose `explainer-2d` for the animated anime-inspired scenes (now the default), or select another visual palette.
5. Download the `clipo-video-*` artifact when the run finishes.

## Batch production and website automation

- The batch workflow accepts 1–5 videos per run and renders them sequentially on one standard GitHub runner.
- Short videos retain the 20–75 second limit. Long-form jobs use `"format": "long-form"` and are validated between 300 and 600 seconds (5–10 minutes). Long-form uses Pip, an original orange-fox storybook educator, with rounded diagrams and brighter navy/orange/blue/mint scenes. The long-form renderer draws at 15 fps internally to control CPU load and encodes the final MP4 at 30 fps. Every output is checked for H.264, 1080×1920, 30 fps, AAC/48 kHz, duration, exact narration/subtitle alignment and loudness.
- The Vercel website calls the private `/api/queue` serverless endpoint. The browser never receives the GitHub token.
- Configure these **Production** environment variables in the Vercel project:
  - `CLIPO_GITHUB_TOKEN`: a GitHub fine-grained token restricted to this repository, with **Actions: Read and write** and repository **Metadata: Read-only**.
  - `CLIPO_ACCESS_KEY`: a private bearer key for the Clipo website. Do not publish it.
- The API accepts a maximum of two active batch runs and rejects additional launches until capacity is available. Each batch is limited to five videos. This is a bounded free-tier production lane, not unlimited industrial infrastructure.
- Workflow artifacts are retained for one day to limit storage use. Download the ZIP after completion.

## Zero-spend safeguards

- Only GitHub-hosted standard runners are used.
- The workflow has a 120-minute timeout and does not create persistent cloud machines. Long-form rendering is more CPU-intensive; GitHub Actions quotas and runner availability still apply.
- No third-party paid API, paid AI credits or external paid stock/music assets are used.
- The public repository contains generic renderer code only. Never commit private scripts, credentials or personal assets.
- GitHub Actions availability and quotas remain governed by GitHub's plan and current policies. The workflow does not deliberately invoke paid services.

## Voice attribution

The renderer uses slower, scene-specific camera movement, distinct money-management illustrations, and readability-gated captions. It downloads the Kokoro-82M quantized ONNX model and its voice pack from the upstream Kokoro ONNX release. The default narration voice is `am_michael` (American male). The speed is set to 0.94 to improve intelligibility and leave room for pauses. Retain the upstream model and voice-pack licensing information when redistributing.

## Honest limitations

This is a 2D motion-design renderer, not cinematic AI footage. The explainer renderer draws and animates layered 2D scenes locally on the GitHub runner at 30 fps. The short-form visual direction uses editorial typography and the approved Student Hustler mascot. Long-form uses a separate, playful storybook direction with Pip the orange fox, rounded educational graphics, and a navy/orange/blue/mint palette. It is a deliberately coherent 2D/2.5D motion-design system, not generated 3D footage; character consistency and scene choreography are produced procedurally. The narration uses a free open-source Kokoro neural voice, not a premium human voice actor. The website-to-cloud batch bridge is implemented, but it stays inactive until the private `CLIPO_GITHUB_TOKEN` is configured in Vercel. The website status panel lists recent runs; final MP4s and subtitles are downloaded from the corresponding GitHub Actions artifact. Never put a GitHub token in frontend code or in a chat.

## Local development

Python 3.11, FFmpeg and the dependencies in `requirements.txt` are required. The workflow downloads the voice model automatically.
