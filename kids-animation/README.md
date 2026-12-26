# Current production direction — Horror-adventure

**Léo & Mia is now being transformed into a cinematic French horror-adventure for ages 8–12.** The original Léo lion and Mia rabbit characters, their 3D rigs and the existing GitHub-based production project are retained. The current first episode is **« La forêt qui chuchote »** (5 minutes, 10 distinct scenes).

- Production renderer: `render_story_horror_3d.py`
- Story file: `examples/leo-mia-first-episode.json`
- Free French dialogue and suspense audio: `audio/render_horror_audio.py`
- Full render workflow: `.github/workflows/leo-mia-first-episode.yml` (manual launch; no automatic upload)
- Full specification: `HORROR_MODE.md`

The older preschool sample files remain only for backward-compatibility tests; they are no longer the editorial direction of the Léo & Mia project.

---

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

## Léo & Mia character continuity
The recurring cast is specified in [characters/LEO-MIA-BIBLE.md](characters/LEO-MIA-BIBLE.md): character silhouettes, color palettes, facial acting, movement, French voice direction, and shot-level rejection criteria. The first speaker-assigned French pilot script is [scripts/leo-mia-share-dialogue.md](scripts/leo-mia-share-dialogue.md). Keep Léo (lion cub) and Mia (rabbit) visually and vocally distinct in every episode.

## Optional AI character-animation research: SCAIL
The requested official [zai-org/SCAIL](https://github.com/zai-org/SCAIL) implementation is tracked in [integrations/SCAIL.md](integrations/SCAIL.md). The same document evaluates the newer official [zai-org/SCAIL-2](https://github.com/zai-org/SCAIL-2) as the preferred candidate for a two-character proof of concept. SCAIL-family models animate visual references from driving-video/pose inputs; they do not supply French dialogue, two voices, sound design, or guaranteed audio lip-sync by themselves.

SCAIL-Preview is a 14B model with short preview clips and separately hosted weights. SCAIL-2 documents multi-character and animal-driving capabilities, but also requires separately downloaded checkpoints, pose preprocessing, and a capable GPU environment. Neither model has been run in this repository yet; no model weights are committed. The existing 2D/Blender renderers remain fallbacks.

A low-resolution Léo/Mia 3D smoke-test story is available at [examples/leo-mia-3d-smoke.json](examples/leo-mia-3d-smoke.json). The dedicated [Blender 4.2 smoke workflow](../.github/workflows/leo-mia-3d-smoke.yml) checks the current procedural 3D renderer separately from SCAIL inference.

## Automated checks
GitHub Actions compiles both renderer scripts and runs unit tests for the shared story contract and 2D frame generation on every push or pull request to this branch. A separate Blender 4.2 workflow renders a five-minute, low-resolution, 1-fps Léo/Mia smoke-test MP4 and uploads it as an artifact. This validates the procedural Blender renderer only; it does not validate SCAIL inference or production-quality character animation.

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