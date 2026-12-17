# Product specification — Wealth Factory Sports

## Vision
A creator studio that turns sports concepts into original short-form animated videos, with an animated comic-book / graphic-novel visual identity by default.

## MVP creation flow
1. Enter a project title, sport, and short script or idea.
2. Select vertical 9:16, horizontal 16:9, or square 1:1 format.
3. Select 15, 30, 45, or 60 seconds and narration language.
4. Keep comics style selected by default.
5. Submit the project to the dedicated GitHub Actions renderer.
6. Review the render result in the separate Sports video library and play/download the MP4.

## Implemented controls
- Sport: football, basketball, tennis, boxing, rugby, athletics, fitness, other.
- Script, title, duration, aspect ratio, language, caption preference.
- Comic visual system: ink outlines, halftone textures, panel layout, impact color, original generic athlete silhouette.
- Deterministic animation and narration without paid generative-video APIs.

## Technical output
- MP4, H.264 video, AAC audio.
- 24 fps in the first deterministic renderer.
- 720×1280 vertical, 1280×720 horizontal, 960×960 square in the first MVP; HD 1080p upgrade follows.
- ffprobe validation before archive publication.
- Poster image and JSON metadata published with each video.

## Library
- Separate Vercel site and serverless API.
- GitHub Releases tagged `sports-*` as the first permanent archive.
- Video cards expose playback and download URLs.
- The API filters releases by sports prefix; it never lists finance videos.

## Next milestones
- Editable scene storyboard and timeline.
- Burned-in synchronized subtitles.
- Character sheets and sport-specific pose libraries.
- 1080p output and richer camera choreography.
- Optional provider adapters only after pricing, licensing, quality, and quota review.

## Rights and trust
Use original fictional athletes and generic uniforms. Never imitate a named athlete or living artist, use protected logos or footage without rights, or invent real match results/statistics. Keep credentials server-side.