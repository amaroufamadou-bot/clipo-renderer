# Wealth Factory Sports Animation

Dedicated workspace for a second Wealth Factory product: AI-assisted animated videos focused on sport.

This project is intentionally isolated from the existing finance/entrepreneurship renderer. Do not edit, rename, delete, or replace the existing renderer, mascot assets, videos, workflows, or the `wealth-factory-english` branch.

## Product goal

Let a creator turn a sports idea, short brief, or script into a polished animated video. The product should support sports storytelling, explainers, training concepts, match-day content, athlete profiles, tactics, and motivational shorts.

## Target creative formats

- 2D motion design and illustrated animation
- Anime-inspired sports storytelling (original designs only)
- Comic-book / graphic-novel animation
- 2.5D scenes with layered depth and camera movement
- Stylized 3D animation when a suitable model is available
- Animated diagrams for tactics, formations, routes, and technique breakdowns

## Planned creation flow

1. Choose a sport (football/soccer, basketball, tennis, combat sports, athletics, rugby, cycling, fitness, or other).
2. Enter a concept, prompt, or script; optionally add a reference image.
3. Choose a visual style, video format, duration, language, narration voice, and subtitle treatment.
4. Generate a storyboard with editable scenes before rendering.
5. Generate or assemble original visual assets and animate the scenes.
6. Add narration, sound design, captions, and transitions.
7. Render and validate the final MP4; provide a preview and downloadable output.

## Initial technical direction

- Keep this project under `sports-animation/`; do not couple it to the finance renderer's content or visual identity.
- Reuse proven infrastructure patterns only where safe (GitHub Actions, FFmpeg, validation, artifact/release publishing).
- Keep AI generation behind a provider adapter so models can be changed without rewriting the editor or renderer.
- Evaluate text-to-video, image-to-video, and image-generation models for sports motion, character consistency, camera control, commercial usage rights, output quality, and cost before selecting a provider.
- Provide a deterministic local/FFmpeg animation fallback for titles, diagrams, scoreboards, and transitions when generative video is unavailable.
- Keep secrets in GitHub Actions/Vercel environment variables; never commit API keys or expose them in browser code.
- Validate codec, resolution, frame rate, duration, audio, captions, and output-file integrity before publishing.

## Proposed repository layout

```text
sports-animation/
  README.md
  docs/
    product-spec.md
    generation-pipeline.md
  app/
    editor/
  engine/
    providers/
    storyboard/
    renderer/
  assets/
    styles/
    sports/
  workflows/
```

The layout above is a target structure, not a claim that those components have already been implemented.

## Non-negotiable safeguards

- Preserve all existing Wealth Factory finance videos and assets.
- Never overwrite the existing renderer workflows or the current finance website/API.
- Do not use real athletes' likenesses, club logos, broadcast footage, or copyrighted characters without the required rights.
- Clearly distinguish generated scenes from real match footage and do not fabricate real match events or statistics.
- Do not publish a provider integration until its pricing, quotas, licensing, and API requirements have been checked.

## Current status

Project scaffold created. This folder currently contains the product brief only; the editor, generation providers, animation engine, and deployment pipeline still need to be implemented and tested.
