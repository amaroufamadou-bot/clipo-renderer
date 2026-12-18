# Clipo Renderer

Cloud-only renderer for original French finance videos. It uses GitHub Actions, FFmpeg, Pillow and the open-source Piper French voice model. No local rendering, paid generation API, API key or secret is required.

## Output

- Vertical 1080 × 1920 MP4, 30 fps, H.264 + AAC at 48 kHz
- French neural narration using Piper `fr_FR-mls-medium` (speaker 1840 / speaker_id 0), tuned for concise short-form pacing
- Anime-inspired 2D character animation with a consistent recurring mascot, expressive facial acting and topic-specific animated scenes
- Business-story scenes for local storefronts, responsive websites, client presentations and proposals
- Faster visual beats, varied layouts, stronger camera push/pull and lateral movement
- Animated subtitle timing and scene-by-scene visual pacing
- Three-word timed SRT captions, transparent lower-third subtitles and on-screen scene text
- Three-beat camera language: push-in, pull-out and lateral drift, alternating by scene
- Voice mastering: rumble removal, EQ, compression, peak limiting and loudness normalization
- JSON metadata and downloadable Actions artifact (1-day retention)

## Run a render

1. Open the **Actions** tab.
2. Select **Render Clipo video** and click **Run workflow**.
3. Enter a title, hook, script and CTA. Use at least 30 words total; 35–50 spoken words is a practical target for a 30–45 second short.
4. Choose `explainer-2d` for the animated anime-inspired scenes (now the default), or select another visual palette.
5. The MP4, subtitles and metadata are published to the permanent GitHub Releases video library; the `clipo-video-*` artifact remains available for one day as a secondary download.

## Batch production and website automation

- The batch workflow accepts 1–5 videos per run and renders them sequentially on one standard GitHub runner.
- Each video must contain at least 30 words and render between 20 and 75 seconds. The batch gate verifies H.264, 1080×1920, 30 fps, AAC/48 kHz, duration and subtitle-file presence before uploading.
- The Vercel website calls the private `/api/queue` serverless endpoint. The browser never receives the GitHub token.
- Configure these **Production** environment variables in the Vercel project:
  - `CLIPO_GITHUB_TOKEN`: a GitHub fine-grained token restricted to this repository, with **Actions: Read and write** and repository **Metadata: Read-only**.
  - `CLIPO_ACCESS_KEY`: a private bearer key for the Clipo website. Do not publish it.
- The API accepts one active batch at a time and rejects additional launches until capacity is available. Each batch is limited to five videos; videos render sequentially on a standard runner to avoid CPU oversubscription. This is a bounded free-tier production lane, not unlimited industrial infrastructure.
- Workflow artifacts are retained for one day to limit storage use. Download the ZIP after completion.

## Zero-spend safeguards

- Only GitHub-hosted standard runners are used.
- The workflow has a 45-minute timeout and does not create persistent cloud machines.
- No third-party paid API, paid AI credits or external paid stock/music assets are used.
- The public repository contains generic renderer code only. Never commit private scripts, credentials or personal assets.
- GitHub Actions availability and quotas remain governed by GitHub's plan and current policies. The workflow does not deliberately invoke paid services.

## Voice attribution

The renderer currently downloads Piper `fr_FR-mls-medium` from the Piper voices repository and selects speaker ID 0 (mapped to speaker 1840 in the model metadata). Check the model card and its bundled license before redistribution.

## Honest limitations

This is a 2D motion-design renderer, not cinematic AI footage. The explainer renderer draws and animates layered 2D scenes locally on the GitHub runner at 30 fps. It is anime-inspired motion design, not generative cinematic footage; character consistency and scene choreography are produced procedurally. The narration remains a free open-source neural voice, not a premium voice actor. The website-to-cloud batch bridge is implemented, but it stays inactive until the private `CLIPO_GITHUB_TOKEN` is configured in Vercel. The website exposes a separate `/api/videos` route that reads permanent GitHub Release MP4 assets; `/api/queue` handles batch submission and recent workflow status. GitHub Actions artifacts remain short-lived diagnostics/download bundles. Never put a GitHub token in frontend code or in a chat.

## Local development

Python 3.11, FFmpeg and the dependencies in `requirements.txt` are required. The workflow downloads the voice model automatically.

## Wealth Factory video quality gate

Every single-video render and every video in a batch is analysed before it can enter the permanent GitHub Releases library.

- The committed benchmark is `quality/wealth-factory-reference.json`, based on `BRAND_MASCOT.md`: navy / cream / orange identity palette, vertical composition, 30 fps, audio and subtitle standards.
- `scripts/verify_video.py` probes the complete MP4, checks codecs, dimensions, frame rate, duration, audio loudness/true peak, subtitle timing, and decodes the full file.
- It samples frames throughout the video to measure near-black frames, image detail, clipping, brand-palette resemblance, lower-third activity and scene/motion diversity.
- Each video receives a weighted score out of 100 and a JSON report. Below 78/100, or with a technical failure, the video is blocked from release. Scores from 65–77 are marked for review and also blocked.
- The report is stored beside each MP4 and published with the release assets.

**Important limitation:** automated image statistics cannot prove that the mascot's exact face, hair lock, WF shield, jacket, trainers, gestures, story relevance or factual content are correct. These aspects are explicitly flagged for human visual review; the score is a screening gate, not a guarantee of artistic quality.
