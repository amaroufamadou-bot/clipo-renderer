# Clipo Renderer

Cloud-only renderer for vertical French finance videos. It uses GitHub Actions, FFmpeg and the open-source Piper French voice model. No local rendering, paid generation API, API key or secret is required.

## What it produces

- 1080 × 1920 (9:16) MP4, H.264 video + AAC narration
- French neural narration using Piper `fr_FR-siwis-medium`
- Animated editorial cards with gentle camera movement
- Phrase-level burned-in captions and a matching SRT subtitle file
- JSON metadata
- Downloadable GitHub Actions artifact (7-day retention)

## Run a render

1. Open the **Actions** tab of this repository.
2. Select **Render Clipo video**.
3. Click **Run workflow**.
4. Enter a title, hook, script and CTA. Use at least 110 words total; 120–160 words is a better target for a 60–90 second TikTok.
5. Choose a visual style and start the workflow.
6. When the run finishes, open its summary and download the `clipo-video-*` artifact. It contains the MP4, SRT and metadata.

## Free-use safeguards

- Only GitHub-hosted standard runners are used.
- The workflow has a 25-minute timeout and does not create persistent cloud machines.
- No third-party paid API or paid AI credits are called.
- The public repository contains generic renderer code only. Do not commit private scripts, credentials or personal assets.
- GitHub Actions availability and quotas are governed by GitHub's current plan and policies. The workflow does not configure a payment method or deliberately invoke paid services.

## Voice attribution\n\nThe French `fr_FR-siwis-medium` voice is provided under CC BY 4.0. Credit: SIWIS French Speech Synthesis Database, J. Yamagishi, P.-E. Honnet, P. N. Garner and A. Lazaridis, University of Edinburgh / CSTR (2017), https://doi.org/10.7488/ds/1705. The same attribution is included in `metadata.json` with each render.\n\n## Current limitation

This first version is manually started from the GitHub Actions tab. Clipo's website does not yet submit jobs or retrieve finished artifacts automatically. That integration requires a securely stored GitHub token and a small job-status bridge; never paste a token into source code or into a chat message.

The included voice is a free open-source French voice. It is clear neural narration, but it is not equivalent to a premium voice-cloning service. The visual system uses original motion graphics rather than generated cinematic footage.

## Local development

Python 3.11, FFmpeg and the dependencies in `requirements.txt` are required. The GitHub workflow downloads the voice model automatically.
