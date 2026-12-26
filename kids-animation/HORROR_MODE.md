# Léo & Mia — Horror-adventure mode

The existing Léo & Mia project is being shifted from preschool stories to **cinematic horror-adventure for ages 8–12**. This is a genre transformation inside the existing project, not a new channel or a new repository.

## What stays
- The original lion cub Léo and rabbit Mia models, their palettes, rigs and animation pipeline.
- The existing 3D Blender renderer and GitHub Actions workflow environment.
- MP4 output, 5–10 minute long-form format and French-language storytelling.

## What changes
- A dedicated horror renderer skin adds moonlit grading, haunted environments, silhouettes, practical amber lights and suspenseful framing.
- The character bible now directs fear, suspicion and earned courage rather than preschool cheerfulness.
- Story validation accepts the 8–12 horror-adventure target age while retaining legacy 2–5 examples for backwards compatibility.
- Horror boundaries: suspense and supernatural menace are allowed; gore, graphic injury and realistic violence are not.
- Visual QA must reject crushed blacks, unreadable faces, repeated shots, short loops masquerading as long episodes, and missing audio.

## First episode direction
**La forêt qui chuchote** — 5 minutes, 10 distinct 30-second scenes. Léo and Mia investigate three knocks that follow them from a forest to an abandoned house. The mystery is supernatural and unsettling, but the characters solve it through observation and teamwork.

## Commands
Preview:
```bash
blender -b -P kids-animation/render_story_horror_3d.py -- kids-animation/examples/leo-mia-horror-preview.json --output leo-mia-horror-preview.mp4 --fps 12 --allow-short-render
```

Full episode:
```bash
blender -b -P kids-animation/render_story_horror_3d.py -- kids-animation/examples/leo-mia-whispering-forest.json --output leo-mia-whispering-forest.mp4 --fps 12
```

YouTube upload remains a separate, explicitly approved step. Default visibility is private.
