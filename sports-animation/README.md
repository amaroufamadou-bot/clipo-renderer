# Wealth Factory Sports Animation

A standalone sports-video product inside the existing repository, isolated under `sports-animation/` and deployed as its own Vercel project.

## Product direction
**Comic-book / graphic-novel animation is the default visual direction.** Original fictional athletes, generic sports kits, strong ink outlines, halftone textures, impact graphics, panel transitions, and high-contrast typography define the product. Other visual styles are not enabled in the first MVP.

## Implemented foundation
- Responsive French-first website with Studio and video-library sections.
- Project form for title, sport, script, duration, language, aspect ratio, and caption preference.
- Deterministic Pillow + FFmpeg renderer with illustrated comic panels, camera push-in, and espeak-ng narration.
- Full HD MP4 output: 1080×1920 vertical, 1920×1080 horizontal, or 1080×1080 square; 24 fps; H.264 video and AAC audio.
- Optional synchronized MP4 subtitle track plus SRT sidecar.
- ffprobe validation before archive publication.
- Sports-only GitHub Actions workflow.
- Permanent video archive using GitHub Releases with `sports-` tag prefix.
- Vercel API for listing sports releases and securely dispatching renders.

## Local renderer
Requirements: Python 3.11+, Pillow, FFmpeg/ffprobe, and espeak-ng.

```bash
python -m pip install Pillow
python sports-animation/engine/render.py --job-json '{"title":"La puissance du sprint","sport":"Athlétisme","script":"Le départ donne le rythme. La poussée crée l'accélération. La régularité construit la performance.","duration":15,"format":"9:16","language":"fr","captions":true,"style":"comics"}'
```

Outputs are written to `sports-animation/output/`.

## Deployment
The standalone Vercel project is live at [wealth-factory-sports.vercel.app](https://wealth-factory-sports.vercel.app). The website is deployed separately from `wealth-factory-os`. To launch renders from the form, configure `SPORTS_GITHUB_TOKEN` as a sensitive Vercel environment variable. Use a fine-grained GitHub token restricted to this repository with **Actions: Read and write** permission; the render workflow uses its own short-lived `GITHUB_TOKEN` to publish releases. Never expose tokens in browser code.

The Vercel project was initially deployed from source files. For automatic deployments on future Git commits, connect the GitHub account to Vercel and link this repository with `sports-animation` as the root directory and `wealth-factory-sports-animation` as the production branch.

## Archive
The library reads only GitHub Releases whose tag starts with `sports-`. Each release contains MP4, poster, JSON metadata, and optional SRT subtitles. Finance releases and `wealth-factory-english` remain untouched. Because the repository is public, published Sports releases and their videos are publicly accessible.

## Limitations and next milestones
The renderer creates animated illustrated comic panels, not photorealistic AI video or realistic full-body athlete motion. The first release is 24 fps. Next milestones are an editable storyboard/timeline, burned-in subtitle option, richer sport-specific character poses, and optional generative providers after pricing, licensing, quality, and quota review. Remote render dispatch remains inactive until the server-side token is configured.

## Rights
Use fictional athletes and original visual compositions. Do not imitate a named living athlete, copy a protected comic character, or use protected club marks or broadcast footage without permission. Clearly distinguish synthetic scenes and never fabricate real match results or statistics.