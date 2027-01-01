# Clipo — product architecture and nomenclature

Version: 0.2.0-alpha  
Status: cloud workspace and authenticated Short/Long render orchestration are implemented on `clipo-saas-shell`; CI is being revalidated after workspace-scoped job tracking and concurrency changes. The inspected Preview has Supabase configured but is missing `CLIPO_GITHUB_TOKEN`, so cloud rendering is disabled until the secret is added and real MP4 end-to-end checks pass. This branch is not production-promoted.

## 1. Product definition

Clipo is a French-first faceless-video production workspace. A creator moves one video through a controlled lifecycle: brief → editorial plan → script → storyboard → assets → edit → quality review → export → optional publication.

Clipo is a product in its own right. Wealth Factory, Ranked Arena and Léo & Mia are independent content projects that may use Clipo's production engine; their brands, characters, scripts, voices and assets must never be merged.

The current storyboard editor also includes a session-scoped undo/redo history for scene snapshots. History resets when switching videos and is not yet persisted across reloads; this is not a multitrack timeline.

## 2. Information architecture

| Area | Screen | Responsibility | Current alpha capability |
|---|---|---|---|
| Overview | Vue d'ensemble | Workspace activity and entry points | Live counters and recent activity; cloud-backed projects when signed in |
| Creation | Créer une vidéo | Capture a structured production brief | Validated form; brief and scene data sync to the authenticated workspace |
| Studio | Studio de montage | Scene ordering, preview and subtitle handling | Editable scene narration, duration (1–180 s), visual intent, transition, duplicate/delete/reorder; session-scoped undo/redo (50 snapshots per video, keyboard shortcuts); SRT/VTT import/export; private short-form MP4 workflow with workspace-scoped music transfer; separate 16:9 long-form workflow (3–10 min) with native French narration and burned-in subtitles. Long-form custom music and true multitrack timeline remain unsupported. |
| Projects | Projets & séries | Organize channels, brands and recurring formats | Cloud-backed project records when signed in; local fallback otherwise |
| Library | Bibliothèque média | Store and inspect user media | Private workspace bucket upload and signed preview when connected; IndexedDB fallback locally |
| Calendar | Calendrier éditorial | Plan content ideas | Local calendar records |
| Distribution | Publication | Prepare channel delivery and approval | Release checklist only; no live platform connection |
| Settings | Paramètres | Workspace preferences and portability | Local settings and JSON backup |

## 3. Domain nomenclature

- **Workspace**: isolated creator environment, settings and membership boundary.
- **Project**: channel, brand, or production universe inside a workspace.
- **Series**: recurring editorial format belonging to one project.
- **Video**: one production unit with one target format and release intent.
- **Brief**: approved input contract for a video (topic, audience, sources, constraints, CTA).
- **Script**: narration and dialogue text, versioned independently from the brief.
- **Scene**: timed editorial unit with narration, visual direction, assets and transition intent.
- **Asset**: source media with MIME type, provenance, rights metadata and storage reference.
- **Timeline**: ordered tracks and clips; not yet implemented as a multitrack editor.
- **Render job**: immutable request to a renderer, with idempotency key and lifecycle state.
- **Artifact**: generated MP4, subtitles, thumbnail, metadata and QA report.
- **Review**: human notes and explicit accept/reject decision tied to an artifact hash.
- **Release**: exact approved artifact plus platform destination, privacy and publication schedule.
- **Usage ledger**: auditable record of compute, storage and platform operations per workspace.
- **Plan**: future billing entitlement; no plans or payments are active in this alpha.

## 4. Video lifecycle states

idea → brief_draft → brief_ready → script_draft → script_approved → storyboard_ready → queued → rendering → render_failed or artifact_ready → in_review → changes_requested or approved → export_ready → release_pending → scheduled or published

Rules:
1. A status may only advance when its acceptance gate has evidence.
2. rendering is not artifact_ready.
3. artifact_ready requires an MP4 file, successful full decode, media metadata, subtitle/thumbnail checks and a QA report.
4. approved is tied to the exact artifact hash; a changed render returns to in_review.
5. Publication requires a separate explicit confirmation for the exact artifact, destination and privacy setting.
6. No silent auto-publication.

## 5. Core records (target schema)

### Workspace
id, owner_id, name, plan_id, created_at, updated_at

### Project
id, workspace_id, name, slug, language, audience, niche, brand_kit_id, default_voice_id, visual_profile_id

### Video
id, project_id, title, brief_id, format, target_duration_seconds, lifecycle_state, created_at, updated_at

### Brief
id, video_id, topic, hook, audience, source_urls[], factual_constraints[], cta, approval_state, version

### Scene
id, video_id, ordinal, narration, visual_prompt, duration_ms, transition, asset_ids[], subtitle_cues[]

### Asset
id, workspace_id, project_id, filename, mime_type, bytes, storage_key, sha256, source_url, rights_status, created_at

### RenderJob
id, video_id, brief_version, scene_manifest_hash, renderer, status, idempotency_key, started_at, finished_at, error_code

### Artifact
id, render_job_id, kind, storage_key, sha256, duration_ms, width, height, fps, codec, qa_status

### Review / Release
Review: id, artifact_id, reviewer_id, decision, notes, reviewed_at  
Release: id, artifact_id, platform, destination_id, privacy, scheduled_at, state, confirmed_at

## 6. Service boundaries

- **Web client**: navigation, forms, editor interactions, local preview and export.
- **Application API**: authorization, workspace ownership, validation, audit logging and idempotent commands.
- **Editorial service**: research dossier, script versions, storyboard and source traceability.
- **Render orchestrator**: queues and monitors GitHub Actions jobs; no browser-held GitHub token.
- **Media service**: private object storage, signed uploads/downloads and retention policies.
- **Distribution service**: OAuth connections, private staging and explicit release approval.
- **Billing/usage service**: entitlement checks, usage ledger, invoices and cancellation.
- **Observability**: job history, error codes, retries, latency and resource accounting.

The current branch implements email/password identity, workspace creation, cloud persistence for projects/videos/briefs/scenes, and private media storage through Supabase RLS and Storage. `/api/config` returns only the public Supabase URL and publishable key; no service-role key or GitHub credential is sent to the browser. Workspace-scoped `/api/clipo-render` and `/api/clipo-longform` routes validate the Supabase session, workspace membership, editor role and project before dispatching fixed workflows through a server-side GitHub token. They perform a GitHub Actions capacity preflight and cap active work at two renders per workspace and twelve across the Clipo branch, returning a retryable 429 instead of silently overloading the runner. Both routes now create a one-object, short-lived signed upload grant for the private `artifacts` bucket and a unique Clipo job ID. The short and long-form GitHub Actions workflows correlate runs by that ID, verify the MP4, then upload it to the workspace/project/job-scoped private object path. `/api/clipo-render-status` revalidates workspace membership, polls the matching workflow, checks that the private MP4 exists and issues a time-limited signed download URL. The Studio keeps a render history, polls active jobs, and syncs job metadata through each video's workspace-protected brief record; signed download URLs are not persisted. These connections are implemented in the development branch, but the live storage upload policy and end-to-end file transfer still require verification against the managed Lovable Cloud backend. The Vercel Preview currently lacks `CLIPO_GITHUB_TOKEN`, so cloud rendering remains disabled until that encrypted server variable is configured and the branch is redeployed. The long-form renderer produces 3–10 minute 16:9 MP4s using French VoxCPM2 narration and subtitle burn-in. `scripts/platform_export.py` creates review packages for seven vertical destinations and three landscape destinations; these are handoff packages, not native platform publishing. The app does not yet expose invitation/role-management screens, billing, platform OAuth or scheduled publishing. The database RPC for cloud rendering intentionally rejects jobs; the authenticated server routes are the current render bridge. The source-research API retrieves up to three HTTPS pages from an explicit institutional-domain allowlist, labels snapshots as not fact-checked, and requires reviewed claims to cite an exact retrieved URL. Script drafting offers three deterministic hook structures and stores the selected hook. The old `/api/queue` endpoint is a restricted GitHub Actions bridge, not a complete multi-user SaaS API; it must not be exposed as such.

## 7. Security and commercialization gates

Before accepting paying customers:
- Verified email, secure sessions, password reset and account deletion.
- Workspace-level authorization on every read/write; no shared browser secret.
- Durable database with migrations, backups and recovery tests.
- Private object storage, signed URLs, upload limits, malware/content validation and retention.
- Server-side GitHub credentials, least privilege, rate limits, idempotency and abuse controls.
- Auditable usage ledger and enforceable quotas.
- Terms, privacy notice, GDPR export/deletion, cookie policy and support contact.
- Billing provider integration, invoices, taxes/VAT handling, cancellation and refunds.
- Production monitoring, alerting, incident response and tested restore procedures.

## 8. Delivery milestones

- **M0 — Product shell (this branch)**: real navigation, working local brief/project/calendar flows, local media library, preview, storyboard reorder, subtitle import/export and workspace backup.
- **M1 — Render control**: authenticated dispatch, job correlation/status polling and private MP4 upload/download are implemented on the development branch; deployed storage-policy and full end-to-end validation remain release gates. Cancellation, retry and a durable render-job table are still missing.
- **M2 — Real editor**: persistent scene graph, multitrack timeline, clip trim/split, audio lanes, subtitle timing and undo/redo.
- **M3 — SaaS foundation**: accounts, database, storage and workspace isolation exist in the alpha; team invitations/roles, quotas, audit trail, durable job ledger and production monitoring remain.
- **M4 — Commercial release**: billing, legal pages, support, platform OAuth, private staging and explicit publishing.
- **M5 — Faceless parity**: research/script assistant, voice library, series automation, multi-platform packaging and natural-language editing agent.

## 9. Acceptance policy

A feature is not counted as complete because it appears in a mockup, README or roadmap. Each feature needs:
1. working implementation;
2. automated test;
3. user-facing interaction test;
4. persistence/error-path test where applicable;
5. evidence from the deployed build or a generated artifact;
6. documented limits.

The 57/100 Faceless comparison remains the previous portfolio audit baseline, not a score for this alpha. Do not raise it until a new audit verifies additional end-to-end capabilities.


## 7. Long-form renderer (branch implementation)

- Entry point: `scripts/clipo_longform.py`; workflow: `.github/workflows/clipo-longform-render.yml`; authenticated dispatch: `POST /api/clipo-longform`.
- Input: French narration script, 450–1,500 words, optional Markdown H1/H2 chapter headings.
- Output target: 3–10 minutes, 1920×1080, H.264/AAC MP4, SRT sidecar, burned-in captions, chapter metadata and QA full-decode.
- Narration: VoxCPM2 French at native speed; each rendered narration chunk must pass the 125–150 WPM gate. No time-stretch or pitch manipulation.
- Visuals: five selectable brand-neutral animated card treatments (editorial, illustration, archive, storytelling, minimal) with restrained camera motion. These are editorial card styles, not a generative B-roll engine and must not be described as equivalent to Faceless's 18 visual styles.
- Narration: four selectable French delivery directions (documentary, pedagogical, dynamic, neutral), preserving the same VoxCPM2 voice identity.
- Delivery: private GitHub Actions artifact, seven-day retention, human review required, no social publishing.
- Known limitations: 3–10 minute range only; no long-form custom music upload yet; chapter visuals are typographic/editorial cards rather than generated scene imagery; no long-form job polling inside Studio until the cloud deployment and status service are completed.


## 8. Developer interfaces

- REST: `POST /api/clipo-render` for short-form jobs and `POST /api/clipo-longform` for long-form jobs. Both require a Supabase bearer session, workspace membership, project ownership within that workspace and a server-side GitHub token. The browser never receives that GitHub token.
- CLI: `python scripts/clipo_cli.py --help` exposes `render-longform`, `package`, `submit-longform`, `plan-series`, `release-prepare`, `release-approve` and `release-upload-private`.
- MCP: `python scripts/clipo_mcp.py` starts a newline-delimited JSON-RPC stdio server with `clipo_render_longform`, `clipo_package_video`, `clipo_submit_longform` and `clipo_plan_series`.
- Cloud submission requires `CLIPO_API_URL`, `CLIPO_ACCESS_TOKEN`, `CLIPO_WORKSPACE_ID` and `CLIPO_PROJECT_ID` in the local environment. Secrets must never be committed or pasted into source files.
- MCP and CLI operations create private review jobs or local export packages only. Neither interface has a publish tool; publication remains a separate future integration with explicit user approval.


The series planner is intentionally review-first: it stores episode topics and dates in a local SQLite history, prevents duplicate topics within a project, exports an ICS calendar and marks every episode `PLANNED_NOT_REVIEWED`. It does not generate or publish episodes automatically. The Studio calendar also supports local recurring series planning (3–100 topics with daily, two-day, weekly or fortnightly cadence) and ICS export; browser calendar entries remain local until a future cloud-calendar persistence layer is added.


## 9. Release approval and YouTube

- `scripts/clipo_release.py` prepares a release folder with a full MP4 decode, H.264/AAC and aspect-ratio check, SRT timing check, SHA-256 hashes, verification report and an initially unapproved approval file.
- A human reviewer must explicitly confirm video, audio, subtitles, media rights and factual accuracy. Approval binds the exact MP4, metadata and subtitle hashes.
- The YouTube adapter hardcodes `privacyStatus=private`; it has no public/unlisted mode. It requires the three OAuth refresh-token secrets and verifies YouTube's returned privacy and disclosure fields.
- `.github/workflows/clipo-private-youtube-upload.yml` is manual-only and requires the source review artifact, reviewer identity, explicit audience/synthetic-media classifications and all five review confirmations. It does not run from a normal render or push.
- YouTube upload is not yet live until the customer configures `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET` and `YOUTUBE_REFRESH_TOKEN` as repository secrets. No credentials are committed or pasted into source.
