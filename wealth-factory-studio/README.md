# Wealth Factory Studio — voice clone + documentary renderer

Free/open-source workflow for Wealth Factory. It is separate from the existing Shorts workflows.

## What it does

1. Opens a Google Colab notebook from this repository.
2. Uploads a short recording of the channel owner's own voice. The reference audio stays in the Colab runtime and is not committed to GitHub.
3. Uses Qwen3-TTS 0.6B Base to synthesize French narration from a script. The owner does not need to read the documentary script aloud.
4. Applies subtle pitch-down and slower pacing as optional post-processing.
5. Creates chapter title cards, kinetic editorial cards, camera-push motion, a 16:9 MP4, a scene-level SRT, and a QA report.
6. Downloads the result as a ZIP. Nothing is published automatically.

## Launch

Open the notebook in Google Colab:

https://colab.research.google.com/github/amaroufamadou-bot/clipo-renderer/blob/wealth-factory-studio/wealth-factory-studio/Wealth_Factory_Studio.ipynb

Choose Runtime → Change runtime type → T4 GPU if available, then run the cells in order.

## Voice reference

- Use only a recording of your own voice or a voice for which you have explicit permission.
- Keep a clean 15–30 second sample, close to the microphone, in a quiet room.
- You do not need to read the documentary script. A natural speaking sample is enough.
- If you can provide the exact transcript of the sample, set REFERENCE_TRANSCRIPT. If not, the notebook uses speaker-embedding-only mode; the official Qwen docs warn that this can reduce cloning quality.
- The notebook reuses the reference recording each session. It does not create a permanent hosted voice profile.
- The subtle pitch adjustment is a post-processing effect, not a guarantee of a deeper natural voice. Review the sample before generating a full episode.

## Important free-tier limitation

Qwen3-TTS is open source (Apache-2.0), but running the model requires substantial compute. The notebook uses a free Colab GPU when one is available. Google can limit or disconnect free GPU sessions; there is no honest way to promise unlimited, always-on, free cloud GPU generation. The video renderer uses FFmpeg and CPU and may take time for long episodes. Save the reference WAV on your phone and keep downloaded project outputs.

## Style direction

The visual language is an original high-energy French explainer/documentary treatment: oversized chapter typography, sharp cuts, numbered sections, dark editorial backgrounds, accent graphics, and slow camera pushes. It is inspired by broad pacing and information-design principles, not a copy of Trash's exact graphics, thumbnails, branding, or assets.

The current renderer uses original graphic cards. When the owner supplies footage or reference clips, those can be mapped to scenes. External footage must be used only with appropriate rights and attribution.

## Output

- wealth_factory_documentary.mp4
- wealth_factory_documentary.srt (scene-level timing estimate, not word-level)
- qa.json

No automatic YouTube upload.
