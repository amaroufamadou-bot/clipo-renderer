# Sports animation pipeline

## Implemented first MVP
1. Website validates and submits the project brief.
2. Vercel `/api/create` validates inputs and dispatches the sports-only GitHub Actions workflow.
3. GitHub Actions checks out `wealth-factory-sports-animation`, installs FFmpeg, Pillow, and espeak-ng.
4. `engine/render.py` splits the script into story beats, draws original comic panels, creates subtle camera push-in frames, synthesizes narration, and composes MP4.
5. ffprobe verifies H.264 video and AAC audio.
6. MP4, poster, and metadata are published to a GitHub Release tagged `sports-<run_id>`.
7. The Vercel library API lists only releases with the sports prefix.

## Provider architecture
The first MVP does not call a paid video-generation provider. Keep any future image/video AI behind a server-side provider adapter with capability discovery, cost estimate, job submission, status polling, normalized output, and licensing metadata.

## Storage
See [storage-and-library.md](storage-and-library.md). GitHub Releases are the durable MVP archive; Actions artifacts are temporary build diagnostics only.

## Operational safeguards
- Keep the render workflow in the repository-level `.github/workflows/sports-animation.yml` and dispatch only on the dedicated sports branch.
- Keep Vercel token and future provider keys server-side.
- Do not retry paid jobs blindly after ambiguous timeouts.
- Validate output before release publication.
- Keep sports releases under `sports-*`, never the finance release namespace.
- Never publish real-athlete likenesses, protected logos, broadcast footage, or fabricated match facts.