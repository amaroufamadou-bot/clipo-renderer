# Clipo Renderer

Cloud-only renderer for original French finance videos. It uses GitHub Actions, FFmpeg, Pillow and the open-source Piper French voice model. No local rendering, paid generation API, API key or secret is required.

## Output

- Vertical 1080 × 1920 MP4, 30 fps, H.264 + AAC at 48 kHz
- French neural narration using Piper `fr_FR-siwis-medium`
- Layered editorial motion graphics, scene progress rail, data motifs and slow camera drift
- Word-group timed SRT captions, burned-in lower-third subtitles and on-screen scene text
- Alternating push-in / pull-out camera motion to vary scene rhythm
- Voice mastering: rumble removal, EQ, compression, peak limiting and loudness normalization
- JSON metadata and downloadable Actions artifact (1-day retention)

## Run a render

1. Open the **Actions** tab.
2. Select **Render Clipo video** and click **Run workflow**.
3. Enter a title, hook, script and CTA. Use at least 110 words total; 130–170 spoken words is a better target for a 60–90 second TikTok.
4. Choose a visual palette and start the workflow.
5. Download the `clipo-video-*` artifact when the run finishes.

## Zero-spend safeguards

- Only GitHub-hosted standard runners are used.
- The workflow has a 25-minute timeout and does not create persistent cloud machines.
- No third-party paid API, paid AI credits or external paid stock/music assets are used.
- The public repository contains generic renderer code only. Never commit private scripts, credentials or personal assets.
- GitHub Actions availability and quotas remain governed by GitHub's plan and current policies. The workflow does not deliberately invoke paid services.

## Voice attribution

The French `fr_FR-siwis-medium` voice is provided under CC BY 4.0. Credit: SIWIS French Speech Synthesis Database, J. Yamagishi, P.-E. Honnet, P. N. Garner and A. Lazaridis, University of Edinburgh / CSTR (2017), https://doi.org/10.7488/ds/1705. The same attribution is included in each render's metadata.

## Honest limitations

This is a substantial motion-design upgrade, not cinematic AI footage. The narration remains a free open-source neural voice, not a premium voice actor. Clipo's public website still cannot securely submit jobs or retrieve artifacts automatically: that requires a private server-side GitHub credential and a status/download bridge. Never put a GitHub token in frontend code or in a chat.

## Local development

Python 3.11, FFmpeg and the dependencies in `requirements.txt` are required. The workflow downloads the voice model automatically.
