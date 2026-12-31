# Wealth Factory Economy — Long-form renderer

A free, GitHub Actions-based 16:9 documentary renderer. It keeps the existing Shorts workflows untouched.

## Quick start

1. Put a Markdown script at `longform/projects/demo/script.md`.
2. Optionally add your recorded narration at `longform/projects/demo/narration.wav` (WAV, 48 kHz recommended). If absent, the workflow uses French eSpeak NG as a temporary voice.
3. Run **Wealth Factory Long-form** from Actions → Run workflow.
4. Download the MP4, SRT, credits CSV and QA report from the workflow artifact.

The renderer creates animated editorial cards from each paragraph. This first executable version deliberately uses original generated graphics rather than downloading unreviewed copyrighted media. The next iterations can add reviewed stock footage, charts and chapter-specific visual assets.

## Local command

```bash
python -m pip install -r longform/requirements.txt
python longform/render.py --project longform/projects/demo/project.json
```

FFmpeg and (for fallback narration only) eSpeak NG must be installed.

## Recorded voice workflow

Keep the script text aligned with your recording. Upload `narration.wav` beside `script.md`, then rerun the workflow. Your recording is used as the master narration; generated fallback speech is not mixed in.

## Output

- `documentary.mp4`: 1920×1080 H.264/AAC
- `documentary.srt`: estimated paragraph-aligned subtitles
- `credits.csv`: original graphics / user-supplied media inventory
- `qa.json`: duration, streams and validation results

Subtitles are paragraph-aligned estimates in this MVP. They will be upgraded to word-level alignment after we settle the audio transcription/alignment path. No automatic YouTube publishing.
