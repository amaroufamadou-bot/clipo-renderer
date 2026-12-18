> **Legacy fallback only.** Wealth Factory's intended production path is GitHub-hosted Actions; you do not need to install or run this pipeline on your computer. See [GitHub cloud production](GITHUB_CLOUD.md). The instructions below are retained only for reference and are not the active production workflow.

# Self-hosted Wealth Factory production

This path renders on a computer you control. It does not require vidIQ, a paid video-generation API, GitHub Actions, a Vercel token, or per-video credits.

## What remains external

- Downloading Python packages and the Piper model requires an internet connection during setup.
- The renderer itself runs locally after dependencies and model files are installed.
- Your computer's CPU, RAM, disk space and render time are the practical production limits.
- Publishing still requires the official platform upload APIs and their permissions. This local pipeline deliberately does not upload or publish anything.

## Requirements

- Python 3.11
- FFmpeg with `ffmpeg` and `ffprobe` on PATH
- A regular and bold font pair: DejaVu Sans or Arial. The renderer searches common Linux, Windows and macOS locations, plus `assets/fonts/`, `fonts/`, or `WEALTH_FACTORY_FONT_DIR`.
- Enough free disk space for temporary scene renders and final MP4s

## One-time setup (Linux / Ubuntu / Debian)

```bash
sudo apt-get update
sudo apt-get install -y ffmpeg fonts-dejavu-core python3.11 python3.11-venv curl
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
mkdir -p models
curl -fL --retry 3 "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx" -o models/en_US-lessac-medium.onnx
curl -fL --retry 3 "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json" -o models/en_US-lessac-medium.onnx.json
```

Check the Piper model card and license before redistribution. Keep model files local; do not commit them to Git.

## Windows setup (PowerShell)

1. Install Python 3.11 and FFmpeg/FFprobe, then add FFmpeg's `bin` folder to your PATH.
2. Install the project dependencies:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
New-Item -ItemType Directory -Force models | Out-Null
Invoke-WebRequest "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx" -OutFile "models/en_US-lessac-medium.onnx"
Invoke-WebRequest "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json" -OutFile "models/en_US-lessac-medium.onnx.json"
```

3. Windows installations normally provide Arial. If you use another font family, place regular and bold DejaVu Sans files in `assets/fonts/`, or set `WEALTH_FACTORY_FONT_DIR` to their folder.
4. Run `python scripts/preflight.py` and resolve every BLOCKED check before rendering.

## Render one video

Create a JSON input file. Example:

```json
{
  "title": "Five Skills That Can Make You Money in 2027",
  "hook": "Five skills can help you earn money in 2027 — and you can start learning for free.",
  "script": "First, video editing. Businesses and creators need short videos every week. Second, copywriting. Write clear product pages, emails and ads that make people take action. Third, web design. Build simple websites for local businesses that need a better online presence. Fourth, automation. Connect everyday tools so businesses save time on repetitive tasks. Fifth, sales. Understand a customer's problem and explain how your service solves it.",
  "cta": "Pick one skill. Study it, build three sample projects, then show your work to potential clients. Follow Wealth Factory for practical ways to build income.",
  "style": "explainer-2d"
}
```

Then run:

```bash
python scripts/run_local.py --input examples/wealth-factory-skills-2027.json
```

The runner executes the test suite, renders the MP4, and invokes `scripts/verify_video.py`. A QA status other than `PASS` blocks the release package. By default, even a technical PASS is held for human viewing because the current automated checks cannot certify factual accuracy, mascot identity, storytelling, or artistic quality.

Watch the entire MP4 and inspect `verification-contact-sheet.jpg`. Rendering and approval are deliberately separate operations: the render command cannot approve its own output.

After watching the complete video and inspecting the contact sheet, explicitly package that already-rendered output:

```bash
python scripts/approve_release.py --work-dir work/five-skills-that-can-make-you-money-in-2027 --confirm-human-review --reviewer "Your name"
```

The approval command checks that the existing report says PASS, the report's SHA-256 matches the exact MP4, and the contact sheet exists. After explicit confirmation, it writes `human-review.json` with the reviewer, UTC timestamp and same MP4 hash. This review record can also be supplied to `release-check` and `queue-add`. The approved package is copied to `releases/<video-slug>/`; an existing package is never silently overwritten. This is a local release folder, not a YouTube/TikTok/Instagram publication.

## Local batch production

Put one JSON brief per video in a folder, then run:

```bash
python scripts/run_batch.py --input-dir episodes
```

The batch runner processes files sequentially, continues after an individual failure, and writes a JSON summary to `work/batch-report.json`. Every video still requires a separate full human review and explicit approval command. Batch production never publishes automatically.

## Independence and realistic limits

- No paid generation credits are consumed by local rendering.
- No single external AI-video provider is required.
- The renderer uses procedural 2D motion design and Piper neural narration; it is not a cinematic text-to-video model.
- The existing GitHub Actions workflows remain optional convenience runners. They are subject to GitHub plan quotas and are not the foundation of the self-hosted path.
- Local rendering may be slower than a hosted GPU service, especially on older computers. Batch production should be introduced only after one-video runs are stable.
- Keep a separate backup of source scripts, mascot assets, voice model license details, and finished release packages.
