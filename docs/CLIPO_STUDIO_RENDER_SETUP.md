# Clipo Studio — secure render dispatch setup

Clipo Studio exposes two authenticated render routes:

- Short: `POST /api/clipo-render` → `.github/workflows/clipo-studio-export-render.yml`.
- Long: `POST /api/clipo-longform` → `.github/workflows/clipo-longform-render.yml`.
- Status and private MP4 delivery: `GET /api/clipo-render-status`.

Both dispatch routes validate the Supabase session, workspace membership, editor role, project ownership and the submitted production brief before they dispatch a fixed workflow. A job is scoped to one workspace, project and immutable job ID. Status polling verifies the same scope before returning a signed private MP4 URL.

## Vercel Preview environment

The following variables must exist in the `clipo-studio-demo` Vercel project for the `clipo-saas-shell` Preview branch:

- `SUPABASE_URL` — configured.
- `SUPABASE_PUBLISHABLE_KEY` — configured; public client key, not a service-role key.
- `CLIPO_GITHUB_TOKEN` — required and missing in the last inspected Preview environment. Add it as an encrypted secret. Use a fine-grained GitHub token restricted to `amaroufamadou-bot/clipo-renderer` with Actions: Read and write and Metadata: Read. It is used only by the Vercel server-side API and is never sent to the browser.
- `CLIPO_APP_ORIGIN` — optional. If omitted, the API restricts requests to the same Vercel host.

Never put a GitHub token in `index.html`, browser storage, a public environment variable, a commit, or a chat message. Do not use a Supabase service-role key in the browser.

## Workflow behavior

- Dispatch target: branch `clipo-saas-shell`; Short and Long use separate fixed workflows.
- Inputs are validated server-side; payloads are capped at 60 KB.
- Short: vertical 9:16 MP4 pipeline. Long: separate 16:9 long-form pipeline; its supported duration and narration constraints are enforced by the API.
- Both workflows receive workspace and job IDs, create a scoped one-time Supabase Storage upload grant, and upload the verified MP4 into the private `artifacts` bucket under `workspace/project/job/clipo-video.mp4`.
- The status endpoint discovers or checks the matching GitHub Actions run, verifies the private object, registers the artifact in the workspace media catalogue, and returns a short-lived signed download URL.
- Capacity guardrails: maximum 2 active Clipo renders per workspace and 12 active renders across the branch. When full, the API returns HTTP 429 with `Retry-After: 45`; it does not dispatch another job.
- A selected cloud-library music asset is transferred through a short-lived Supabase signed URL after workspace membership and path validation. The workflow accepts only HTTPS Supabase Storage URLs, blocks redirects, enforces an audio MIME type and a 20 MB limit, and never prints the signed URL. Local-only assets must first be re-imported into the cloud library.
- No YouTube upload or public publication is triggered.

**Important:** the server-side token is currently missing from Preview, so the real render buttons remain disabled. The API/workflow code is present, but do not claim a successful cloud render until the token is configured and an end-to-end MP4 has been generated, decoded, checked and downloaded from the private library.

## Validation checklist

1. Add `CLIPO_GITHUB_TOKEN` as a Preview-only encrypted Vercel variable for branch `clipo-saas-shell`.
2. Redeploy the latest `clipo-saas-shell` commit to Vercel Preview.
3. Confirm `GET /api/health` reports cloud, Short and Long rendering ready.
4. Sign in, create a cloud project and save a valid Short brief; launch the render.
5. Poll the render status until `ready`; confirm the MP4 exists in the private `artifacts` bucket and appears in the workspace library.
6. Download the MP4 and run full decode, duration, resolution, audio and visual QA. Repeat for a Long project.
7. Test a non-member, a viewer role, a foreign workspace/project ID, duplicate dispatches, concurrency limits, retries and signed-link expiry.
8. Do not merge PR #95 or promote Production until both browser-to-MP4 paths pass end to end.
