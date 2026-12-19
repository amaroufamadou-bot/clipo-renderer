# Kids Story Animation Engine

Independent long-form animated storytelling engine for preschool audiences (roughly ages 2–5).

## Editorial routing
- Shorts / short videos: finance workflow (unchanged).
- Long-form videos (5–10 minutes): children's animated stories only.
- This module is isolated under `kids-animation/` on branch `kids-story-animation`. It must not import, modify, or share assets with Wealth Factory finance workflows.

## Visual direction
This is an animation renderer, not a slideshow or a collection of static designs. Characters are drawn as reusable cartoon actors with action controls: `idle`, `walk`, `run`, `jump`, `wave`, and `dance`. Arms and legs animate, bodies bounce, characters blink and move their mouths, and the camera adds a gentle push/pull. Set `action` on a character or scene and optionally set `speed` on a character. This is a procedural 2D animation foundation, not yet a full 3D character-rig system. Background elements such as clouds and stars also move. Scenes are rendered frame-by-frame and encoded into MP4 by FFmpeg.

## Preschool production principles
Use successful preschool media as broad production research, not as a template to reproduce. The target direction is:
- **Child-height staging:** compose shots from a young child's point of view; keep the active character and the important object clearly visible.
- **Soft, readable design:** rounded silhouettes, friendly original character designs, uncluttered sets, bright but balanced colors, and clear separation between foreground and background.
- **Expressive acting:** readable facial expressions, eye direction, gestures, anticipation, and follow-through; avoid characters that only slide across the screen.
- **Purposeful motion:** use gentle body bounce, secondary motion, clear walk cycles, turns, interactions, and varied camera framing. Every movement should support the story.
- **Music and participation:** use original or properly licensed music, simple recurring motifs, call-and-response moments, repetition, and pauses that invite children to answer or imitate a movement.
- **Everyday learning:** build stories around familiar preschool experiences (sharing, tidying, bedtime, friendship, feelings, colors, counting) and resolve small conflicts calmly and positively.
- **Comfortable rhythm:** keep the action understandable, avoid frantic cuts or constant visual noise, and allow time for a child to recognize what is happening.

These are creative targets, not claims that the current procedural renderer already achieves full 3D animation, professional lip-sync, or finished music production. Do not copy CoComelon characters, names, songs, scripts, episode plots, or distinctive scene designs. Build a separate original universe with its own cast, silhouettes, palette, voices, and music.

## Two rendering engines
The same story JSON can be rendered with either engine:
- **2D (default):** Pillow-based frame renderer; requires Python, Pillow, and FFmpeg.
- **3D (optional):** a separate Blender-based renderer that builds a stylized 3D scene with lit 3D characters, a camera, environment geometry, and animated actor transforms. It requires Blender installed and available on PATH, plus FFmpeg for optional audio muxing.

Render in 2D:
```bash
python kids-animation/render_story.py kids-animation/examples/leo-shares.json --output leo-2d.mp4 --engine 2d
```

Render in 3D:
```bash
python kids-animation/render_story.py kids-animation/examples/leo-shares.json --output leo-3d.mp4 --engine 3d
```

If Blender is installed under a nonstandard executable name or location, pass its executable name/path with `--blender`:
```bash
python kids-animation/render_story.py kids-animation/examples/leo-shares.json --output leo-3d.mp4 --engine 3d --blender /path/to/blender
```

Both modes read the same scene descriptions, character names, colors, positions, and actions. The 2D engine remains the default so existing workflows continue to work. The first 3D engine is a procedural stylized 3D foundation with animated body/limb actions and a simple procedural mouth-speaking cue. The mouth cue is not synchronized to narration. It is not yet a professional character-rig, audio-driven facial lip-sync, or motion-capture pipeline. Rendering 5–10 minutes in 3D can take substantially longer and requires a capable computer.

## Optional AI character-animation research: SCAIL
The official [zai-org/SCAIL](https://github.com/zai-org/SCAIL) implementation is tracked as an optional backend candidate in [integrations/SCAIL.md](integrations/SCAIL.md). SCAIL uses visual reference and driving-video conditioning to generate character motion; it is not a drop-in renderer and does not create French dialogue, character voices, sound design, or guaranteed lip-sync by itself.

The upstream project describes a 14B preview model with short preview clips (around 5 seconds at 512p), separately hosted model weights, and pose preprocessing. It therefore needs a separate GPU-capable inference environment; it must not be added to the lightweight GitHub Actions render job. No model weights are vendored, and no SCAIL inference has yet been run in this project. The existing 2D/3D renderers remain available as fallbacks.

## Automated checks
GitHub Actions compiles both renderer scripts and runs unit tests for the shared story contract and 2D frame generation on every push or pull request to this branch. The Blender renderer is syntax-checked in CI, but a true Blender render still requires a runner with Blender 4.2+ installed; CI does not claim that a 3D MP4 has been rendered.

Run the local checks:
```bash
python -m pip install Pillow
python -m compileall -q kids-animation
cd kids-animation && python -m unittest discover -s tests -v
```

## Requirements
- Python 3.10+
- Pillow (2D engine)
- FFmpeg available on PATH
- Blender 4.2+ available on PATH (3D engine only; required for Eevee Next)

Install:
```bash
python -m pip install Pillow
```

## Render the example
```bash
python kids-animation/render_story.py kids-animation/examples/leo-shares.json --output leo-shares.mp4 --engine 2d
```

The example is 6 minutes long (6 scenes × 60 seconds). For a real production, replace the example's dialogue/narration with a reviewed child-friendly script and supply a narration track:
```bash
python kids-animation/render_story.py kids-animation/examples/leo-shares.json --output leo-shares.mp4 --audio narration.wav --engine 2d
```

The optional audio is muxed into the finished MP4. Without it, the video is still rendered with animated character dialogue cues and on-screen captions; no synthetic voice is claimed.

## Story format
The formal shared JSON contract is documented in [story.schema.json](story.schema.json). Both engines use the same `story_validation.py` validator before rendering. It checks JSON root and field types, scene-duration totals, supported scene/character actions, animal types, names, RGB hex colors, normalized positions, character speed (0.1–5), preschool target age, FPS, and resolution limits.

Each story defines a title, target age, duration, and scenes. Every scene has a setting, characters, and a short line. The renderer validates the 5–10 minute duration and creates a continuous vertical 9:16 cartoon animation at 24 fps.

## Production quality gates
Before publishing, review:
1. Script language, age appropriateness, and positive/non-frightening resolution.
2. Character continuity and readable captions.
3. Full video playback, audio sync/levels, and final duration.
4. Rights/permissions for any separately supplied music, voice, or assets.

This is the first isolated rendering foundation. A full production pipeline still needs story generation/review, voice generation, richer character rigs, sound design, automated QA, and publishing integration.