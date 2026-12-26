# Clipo Renderer

Cloud-only renderer for Wealth Factory finance videos. It uses GitHub Actions, FFmpeg, Pillow and open-source Kokoro ONNX voices. No local rendering or paid generation API is required.

## Output

- Shorts: vertical 1080 × 1920 MP4, 30 fps, H.264 + AAC at 48 kHz\n- French long-form: 1920 × 1080 MP4 (16:9), 30 fps, H.264 + AAC at 48 kHz, 5–10 minutes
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
- Short videos retain the 20–75 second limit. Long-form jobs use `"format": "long-form"` and are validated between 300 and 600 seconds (5–10 minutes). The dedicated Wealth Factory French workflow uses the official Student Hustler mascot, French Kokoro voice `ff_siwis`, finance motion design and a 16:9 final master. The existing Pip storybook character remains available for explicitly selected storybook jobs. Long-form rendering draws at 15 fps internally to control CPU load and encodes the final MP4 at 30 fps. Outputs are checked for codec, resolution, frame rate, duration, exact narration/subtitle alignment, thumbnail and loudness.
- The Vercel website calls the private `/api/queue` serverless endpoint. The browser never receives the GitHub token.
- Configure these **Production** environment variables in the Vercel project:
  - `CLIPO_GITHUB_TOKEN`: a GitHub fine-grained token restricted to this repository, with **Actions: Read and write** and repository **Metadata: Read-only**.
  - `CLIPO_ACCESS_KEY`: a private bearer key for the Clipo website. Do not publish it.
- The API accepts a maximum of two active batch runs and rejects additional launches until capacity is available. Each batch is limited to five videos. This is a bounded free-tier production lane, not unlimited industrial infrastructure.
- Workflow artifacts are retained for one day to limit storage use. Download the ZIP after completion.

## Wealth Factory French long-form\n\nUse **Actions → Wealth Factory FR — Long-form production → Run workflow**. Enter a French title, opening hook, 600–1,400 words across the hook, narration and CTA (at least 500 words in the narration), a CTA and visual style. The renderer also checks the actual synthesized voice duration and blocks anything outside 5–10 minutes.\n\nThe workflow uses the free Kokoro ONNX French voice `ff_siwis`, the official Student Hustler mascot, music, synchronized subtitles, a 1280×720 thumbnail and metadata. The default `explainer-2d` style avoids random external stock-photo inserts. The landscape finalizer places the existing portrait scene composition in a centered 16:9 canvas with a blurred side-fill; this is a landscape YouTube master, not yet a fully native 16:9 scene layout. The MP4 and supporting files are retained in a GitHub Actions artifact for 14 days. The workflow never publishes automatically; human review is required.\n\n## Zero-spend safeguards

- Only GitHub-hosted standard runners are used.
- The workflow has a 120-minute timeout and does not create persistent cloud machines. Long-form rendering is more CPU-intensive; GitHub Actions quotas and runner availability still apply.
- No third-party paid API, paid AI credits or external paid stock/music assets are used.
- The public repository contains generic renderer code only. Never commit private scripts, credentials or personal assets.
- GitHub Actions availability and quotas remain governed by GitHub's plan and current policies. The workflow does not deliberately invoke paid services.

## Voice attribution

The renderer uses slower, scene-specific camera movement, distinct money-management illustrations, and readability-gated captions. It downloads the Kokoro-82M quantized ONNX model and its voice pack from the upstream Kokoro ONNX release. The English batch voice is `am_michael` (American male); the French long-form workflow uses `ff_siwis`. Voice speed is configured per workflow to improve intelligibility and leave room for pauses. Retain the upstream model and voice-pack licensing information when redistributing.

## Honest limitations

This is a 2D motion-design renderer, not cinematic AI footage. The explainer renderer draws and animates layered 2D scenes locally on the GitHub runner at 30 fps. The short-form visual direction uses editorial typography and the approved Student Hustler mascot. Wealth Factory French long-form uses the same official mascot and navy/gold finance identity. Explicit storybook jobs may still use Pip the orange fox. It is a deliberately coherent 2D/2.5D motion-design system, not generated 3D footage; character consistency and scene choreography are produced procedurally. The narration uses a free open-source Kokoro neural voice, not a premium human voice actor. The website-to-cloud batch bridge is implemented, but it stays inactive until the private `CLIPO_GITHUB_TOKEN` is configured in Vercel. The website status panel lists recent runs; final MP4s and subtitles are downloaded from the corresponding GitHub Actions artifact. Never put a GitHub token in frontend code or in a chat.

## Local development

Python 3.11, FFmpeg and the dependencies in `requirements.txt` are required. The workflow downloads the voice model automatically.
