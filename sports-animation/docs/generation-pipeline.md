# Generation pipeline — Wealth Factory Sports Animation

## Pipeline stages

1. **Brief intake** — validate the sport, topic, audience, duration, format, language, and rights declarations for uploaded references.
2. **Script planning** — draft a concise narration and visual outline; preserve user-supplied facts and flag missing event/statistical details.
3. **Storyboard** — produce structured scenes with timestamps, narration, visual prompt, camera direction, style, and transition.
4. **Asset generation** — create original scene images or video clips through a provider adapter; cache assets by project and scene revision.
5. **Animation fallback** — render diagrams, typography, scoreboards, arrows, transitions, and layered 2D motion with FFmpeg when generated clips are unavailable.
6. **Audio** — synthesize narration with a licensed voice model; mix only music and effects that are cleared for the intended use.
7. **Composition** — normalize scene dimensions, frame rate, audio, and subtitle timing; assemble the final MP4.
8. **Validation** — verify duration, resolution, frame rate, codecs, audio stream, subtitle timing, and file integrity.
9. **Publication** — store the output in a controlled artifact/release location and return a preview and download link.

## Provider adapter contract

Each provider integration should expose the same internal operations:

- capability discovery (text-to-video, image-to-video, image generation, duration, aspect ratios)
- estimate usage/cost before generation
- submit a generation job
- poll or receive job completion
- retrieve generated assets
- return normalized errors and usage metadata

Provider-specific request/response formats must stay inside the adapter. Do not bind the editor directly to a vendor API.

## Job and storage model

A render job should track:
- project ID and immutable project revision
- requested format, duration, language, and style
- storyboard revision and scene-level job IDs
- provider/model identifiers and estimated/actual usage
- status: queued, planning, generating, composing, validating, completed, failed, or cancelled
- output URLs, checksums, and validation report

Use bounded concurrency, retries with backoff, idempotency keys, and per-user quotas. Never retry a paid generation blindly after an ambiguous timeout.

## Security and operations

- Store provider credentials only in server-side secret storage.
- Restrict GitHub workflow permissions to the minimum required.
- Do not log prompts containing private data or credentials.
- Keep generated assets and published videos in a separate namespace from the existing finance renderer.
- Apply retention limits and provide deletion controls for user-generated assets.
- Record provider license and model version for each generated asset.

## Initial implementation order

1. Create the project/editor data model and storyboard schema.
2. Implement the deterministic 2D motion-graphics fallback.
3. Add render-job orchestration and technical validation.
4. Evaluate candidate image/video generation providers against sports motion and character consistency.
5. Implement one provider adapter only after quality, cost, terms, and API access are verified.
6. Add narration, captions, and export UX.
