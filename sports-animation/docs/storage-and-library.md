# Sports video storage and library

## Separation
The Sports library is independent from the Wealth Factory finance releases. Sports renders use release tags prefixed with `sports-`; the existing finance release tags, workflows, assets, and `wealth-factory-english` branch are not modified.

## MVP storage
- MP4 video, JPEG poster, and JSON metadata are published as assets of a GitHub Release.
- `sports-animation/api/library.js` lists only releases whose tag starts with `sports-`.
- The Vercel site displays title, sport, date, poster, playback, and download links.
- GitHub Releases are the durable archive in this first iteration; GitHub Actions artifacts are temporary build outputs and are not the library.

## Trigger security
The browser never receives a GitHub token. The Vercel serverless endpoint `/api/create` reads `SPORTS_GITHUB_TOKEN` from server-side environment variables and dispatches `.github/workflows/sports-animation.yml` on the dedicated sports branch. The token must have minimum Actions write and Contents write permissions for this repository. Do not put it in HTML, JavaScript bundles, commits, or browser storage.

## Vercel
Deploy the project with root directory `sports-animation`. The app is a static HTML site with Node serverless functions in `api/`. Configure `SPORTS_GITHUB_TOKEN` as a sensitive Vercel environment variable before enabling the creation form. Use a separate Vercel project and domain from `wealth-factory-os`.

## Future storage migration
If video volume or bandwidth grows, migrate MP4 assets to object storage (for example, an S3-compatible bucket) and retain GitHub Releases for build provenance and metadata. Do not use the Git repository itself as the binary video bucket.

## Retention and deletion
Release assets are persistent until the release is deleted. A future authenticated admin interface should implement explicit delete/retention controls before allowing multiple users to upload private content.