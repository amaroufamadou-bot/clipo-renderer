# Sports video storage and library

## Separation
The Sports library is independent from Wealth Factory finance releases. Sports renders use release tags prefixed with `sports-`; the existing finance release tags, workflows, assets, and `wealth-factory-english` branch are not modified.

## MVP storage
- MP4 video, JPEG poster, JSON metadata, and optional SRT subtitles are published as assets of a GitHub Release.
- `sports-animation/api/library.js` lists only releases whose tag starts with `sports-` and reads each video metadata file.
- The Vercel site displays title, sport, date, poster, duration, and playback/download links.
- GitHub Releases are the persistent MVP archive; GitHub Actions artifacts are temporary build outputs, not the library.

## Trigger security
The browser never receives a GitHub token. The Vercel serverless endpoint `/api/create` reads `SPORTS_GITHUB_TOKEN` from server-side environment variables and dispatches `.github/workflows/sports-animation.yml` on the dedicated sports branch. Use a fine-grained GitHub token restricted to this repository with **Actions: Read and write** permission. The workflow itself uses its short-lived `GITHUB_TOKEN` with `contents: write` to publish releases. Never put tokens in HTML, JavaScript bundles, commits, or browser storage.

## Vercel
The site is deployed as a separate Vercel project `wealth-factory-sports`. For automatic future deployments, connect the repository to this project with the sports branch selected as the production branch and set root directory to `sports-animation`. Configure `SPORTS_GITHUB_TOKEN` as a sensitive Vercel environment variable before enabling remote render dispatch.

## Future storage migration
If video volume or bandwidth grows, migrate MP4 assets to object storage (for example, an S3-compatible bucket) and retain GitHub Releases for build provenance and metadata. Do not use the Git repository itself as the binary video bucket.

## Retention and deletion
Release assets are persistent until the release is deleted. A future authenticated admin interface should implement explicit delete/retention controls before allowing multiple users to upload private content.