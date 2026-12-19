# Kids Story Animation Engine

Independent long-form animated storytelling engine for preschool audiences (roughly ages 2–5).

## Editorial routing
- Shorts / short videos: finance workflow (unchanged).
- Long-form videos (5–10 minutes): children's animated stories only.
- This module is isolated under `kids-animation/` on branch `kids-story-animation`. It must not import, modify, or share assets with Wealth Factory finance workflows.

## Visual direction
This is an animation renderer, not a slideshow or a collection of static designs. Characters are drawn as reusable cartoon actors with action controls: `idle`, `walk`, `run`, `jump`, `wave`, and `dance`. Arms and legs animate, bodies bounce, characters blink and move their mouths, and the camera adds a gentle push/pull. Set `action` on a character or scene and optionally set `speed` on a character. This is a procedural 2D animation foundation, not yet a full 3D character-rig system. Background elements such as clouds and stars also move. Scenes are rendered frame-by-frame and encoded into MP4 by FFmpeg.

## Requirements
- Python 3.10+
- Pillow
- FFmpeg available on PATH

Install:
```bash
python -m pip install Pillow
```

## Render the example
```bash
python kids-animation/render_story.py kids-animation/examples/leo-shares.json --output leo-shares.mp4
```

The example is 6 minutes long (6 scenes × 60 seconds). For a real production, replace the example's dialogue/narration with a reviewed child-friendly script and supply a narration track:
```bash
python kids-animation/render_story.py kids-animation/examples/leo-shares.json --output leo-shares.mp4 --audio narration.wav
```

The optional audio is muxed into the finished MP4. Without it, the video is still rendered with animated character dialogue cues and on-screen captions; no synthetic voice is claimed.

## Story format
Each story defines a title, target age, duration, and scenes. Every scene has a setting, characters, and a short line. The renderer validates the 5–10 minute duration and creates a continuous vertical 9:16 cartoon animation at 24 fps.

## Production quality gates
Before publishing, review:
1. Script language, age appropriateness, and positive/non-frightening resolution.
2. Character continuity and readable captions.
3. Full video playback, audio sync/levels, and final duration.
4. Rights/permissions for any separately supplied music, voice, or assets.

This is the first isolated rendering foundation. A full production pipeline still needs story generation/review, voice generation, richer character rigs, sound design, automated QA, and publishing integration.
