# Wealth Factory Sports Animation

A standalone sports-video product inside the existing repository, isolated under `sports-animation/` and deployed as its own Vercel project.

## Product direction
**Comic-book / graphic-novel animation is the default visual direction.** Original fictional athletes, generic sports kits, strong ink outlines, halftone textures, impact graphics, panel transitions, and high-contrast typography define the product. Other visual styles are not enabled in the first MVP.

## Implemented foundation
- Responsive French-first website with Studio and video-library sections.
- Project form for title, sport, script, duration, language, aspect ratio, and caption preference.
- Deterministic Pillow + FFmpeg renderer with illustrated comic panels, camera push-in, and espeak-ng narration.
- H.264 MP4 / AAC audio output and ffprobe validation.
- Sports-only GitHub Actions workflow.
- Permanent video archive using GitHub Releases with `sports-` tag prefix.
- Vercel API for listing sports releases and securely dispatching renders.

## Local renderer
Requirements: Python 3.11+, Pillow, FFmpeg/ffprobe, and espeak-ng.

```bash
python -m pip install Pillow
python sports-animation/engine/render.py --job-json '{"title":"La puissance du sprint","sport":"Athlétisme","script":"Le départ donne le rythme. La poussée crée l'accélération. La régularité construit la performance.","duration":15,"format":"9:16","language":"fr","style":"comics"}'
```

Outputs are written to `sports-animation/output/`.

## Deployment
Create a separate Vercel project connected to this repository with root directory `sports-animation`. The site uses static HTML and Node serverless functions. Set `SPORTS_GITHUB_TOKEN` as a sensitive Vercel environment variable with minimum repository permissions needed to dispatch Actions and publish release assets. Never expose it in browser code.

## Archive
The library reads only GitHub Releases whose tag starts with `sports-`. Each release contains MP4, poster, and JSON metadata. Finance releases and `wealth-factory-english` remain untouched.

## Limitations and next milestones
The initial renderer produces animated illustrated comic panels, not photorealistic AI video or realistic full-body athlete motion. The first release is 24 fps and uses 720p-class dimensions; upgrade to 1080p, synchronized burned-in subtitles, editable storyboard/timeline, and richer sport-specific character poses in subsequent iterations. A server-side token is required to launch remote renders from the website.

## Rights
Use fictional athletes and original visual compositions. Do not imitate a named living athlete, copy a protected comic character, or use protected club marks or broadcast footage without permission. Clearly distinguish synthetic scenes and never fabricate real match results or statistics.