# Clipo Studio — secure render dispatch setup

The Studio render button calls `POST /api/clipo-render`. The API validates the Supabase session, workspace membership and project access before dispatching the private MP4 workflow.

## Vercel Preview environment

The following variables must exist in the `clipo-studio-demo` Vercel project for the `clipo-saas-shell` Preview branch:

- `SUPABASE_URL` — already configured.
- `SUPABASE_PUBLISHABLE_KEY` — already configured; this is a public client key, not a service-role key.
- `CLIPO_GITHUB_TOKEN` — **required and currently missing from the inspected Preview environment**. Add it as an encrypted secret. Use a fine-grained GitHub token restricted to `amaroufamadou-bot/clipo-renderer` with Actions: Read and write and Metadata: Read. The token is used only by the Vercel server-side API to call `workflow_dispatch`; it is never sent to the browser.
- `CLIPO_APP_ORIGIN` — optional. If omitted, the API restricts requests to the same Vercel host.

Never put a GitHub token in `index.html`, browser storage, a public environment variable, a commit, or a chat message. Do not use a service-role Supabase key.

## Workflow behavior

- Dispatch target: `clipo-saas-shell` / `clipo-studio-export-render.yml`.
- Input: validated Clipo Studio JSON, maximum 60 KB.
- Output: private GitHub Actions review artifact, retained for 7 days.
- No YouTube upload or public publication is triggered.
- Current engine scope: Short 9:16. Long-form requests are rejected rather than silently converted.
- A selected cloud-library music asset is transferred through a short-lived Supabase signed URL created server-side after workspace membership and path validation. The workflow accepts only HTTPS Supabase Storage URLs, blocks redirects, enforces an audio MIME type and a 20 MB limit, and never prints the signed URL. Local-only assets must first be re-imported into the cloud library.
- The selected music gain is passed to the renderer within the validated 0–35% Studio range. The renderer applies its own bounded mix gain and peak limiter.

## Validation checklist

1. Confirm the three server-side variables are present for the preview branch.
2. Deploy the latest `clipo-saas-shell` commit to Vercel Preview.
3. Sign in to Clipo Studio and create a cloud project.
4. Save a Short brief with at least 30 spoken words and a CTA.
5. Launch the MP4 render from Studio.
6. Confirm the workflow accepts the JSON, produces an MP4, passes `scripts/verify_video.py`, and uploads the private artifact.
7. Do not merge PR #95 until the browser-to-MP4 path passes end to end.
