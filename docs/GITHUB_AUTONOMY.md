# Wealth Factory — GitHub-first operations

## What is automated

The workflow .github/workflows/wealth-factory-autonomous.yml runs on GitHub-hosted infrastructure. No local computer, local database or local installation is required from the owner to compile and render an episode.

1. A source-linked editorial brief is committed under the repository (recommended: episodes/inbox/).
2. The operator dispatches the workflow with the brief path only.
3. The workflow counts durable human-review issues to assign the next episode number and creative mode. The two previously published episodes are preserved as the sequence offset in config/video-cadence.json. A successful render and QA handoff advances the sequence automatically; failed runs do not.
4. GitHub Actions installs FFmpeg and Python dependencies, downloads the Piper voice model into the ephemeral runner, compiles the episode, renders it and runs technical QA.
5. The MP4, subtitles, contact sheet, source dossier and QA report are uploaded as a 30-day artifact.
6. Only after technical QA PASS, the workflow creates a GitHub issue for human fact-check and full-video review.

## Scheduled topic discovery

The workflow .github/workflows/editorial-scout.yml runs on weekdays and can also be started manually. It reads config/editorial-feeds.json, fetches only HTTPS feeds from explicitly allowlisted domains, and creates persistent GitHub issues for new candidates. Existing issue source markers prevent repeat submissions.

Configured sources are official feeds from the Consumer Financial Protection Bureau, the Federal Reserve Board and the U.S. Securities and Exchange Commission. Feed titles and summaries are discovery signals only. Scores are heuristic; all candidates remain unverified and require source review.

## What is deliberately not automatic

- The RSS scout discovers candidate stories; it does not prove a claim or create a trustworthy finished script.
- A structured brief must contain source-to-claim links. Financial, legal, statistical and platform-policy claims need primary or official sources.
- A technical PASS does not prove originality, factual accuracy, mascot consistency, viewer value or monetization eligibility.
- No video is automatically uploaded or made public. Human fact-check, full playback, release approval and explicit YouTube metadata are still required.
- The cadence is assigned automatically from the sequence offset plus successful human-review handoffs recorded as GitHub issues. Re-running a production run that already created its review issue is blocked to prevent duplicate rendering or sequence drift.

## Dispatch

Open Actions → Wealth Factory autonomous cloud episode → Run workflow. Supply only a repository path to a source-linked JSON brief. The workflow assigns the next video number and creative mode from the published counter.

A wrong mode or an experimental brief without both experiment_note and distinctive_value is blocked before rendering.

## Infrastructure limits and secrets

GitHub-hosted runners are ephemeral and subject to GitHub Actions minutes, storage and artifact-retention limits. This design removes dependence on the owner's computer; it does not create unlimited compute.

YouTube publishing is not enabled by this workflow. Enabling it requires a properly configured YouTube Data API OAuth application and protected GitHub environment/secrets. Credentials must never be committed to the repository. Public publishing must remain gated by explicit per-video metadata approval and the release record.

No paid vidIQ generation credits are used by this workflow. FFmpeg, Python and Piper are used for rendering and speech synthesis.


## Local open-model editorial drafting

The separate workflow .github/workflows/editorial-draft.yml accepts one source URL, publisher and source title. It runs on a GitHub-hosted runner and:

1. Fetches the source only when its HTTPS hostname exactly matches config/editorial-feeds.json allowlist; redirects are checked again.
2. Rejects non-HTML content, oversized pages and pages with too little readable text.
3. Saves a timestamped source snapshot with SHA-256 digest.
4. Runs Qwen2.5 1.5B locally through Ollama on the ephemeral runner. No paid LLM API or vidIQ credits are used.
5. Saves a clearly marked unverified English draft and creates a human-review issue.

This is a research-and-drafting assistant, not an autonomous fact-checker. Model-generated [S1] markers are only references to the input source; they do not prove that the linked source supports the sentence. The output cannot be passed directly to the renderer. A human must verify the source and each claim, add original analysis and build the structured source-to-claim brief before production.

The model is downloaded for each fresh runner unless GitHub cache is later configured. Download/inference consume Actions time and depend on GitHub runner availability and Ollama/model distribution availability. No paid generation credits are involved.


## Candidate-to-draft handoff

The workflow .github/workflows/approved-topic-draft.yml connects discovery to research. After the editorial scout creates a candidate issue, a human must apply the `research-approved` label. The scout workflow ensures that label exists before creating candidate issues.

Applying the label starts a GitHub-hosted job that:
1. Confirms the event is a newly applied `research-approved` label on an open Wealth Factory candidate issue.
2. Extracts the source URL from the candidate's canonical marker and rechecks it against the exact HTTPS allowlist.
3. Downloads and hashes the source, then runs the local Qwen2.5 1.5B model through Ollama.
4. Stores the unverified draft and source snapshot as a 30-day artifact.
5. Creates one deduplicated human-review issue for that source.

The label means "selected for research", not "fact-checked", "approved for rendering" or "approved for publication". A draft never enters the renderer automatically. These issue-triggered workflows become active only after this PR is merged into the default branch.


## Mandatory editorial gate on all render entry points

The batch renderer requires a `brief_path` for every item and validates every brief before any item starts rendering. The legacy direct render workflows also require a reviewed JSON brief and run the same fail-closed policy preflight before installing/rendering. The manual local-model draft workflow is separate and is the only issue-independent draft route; it cannot start from the `research-approved` label. The candidate issue label is handled only by `approved-topic-draft.yml`.

## YouTube upload staging (private by default)

The manual workflow `.github/workflows/youtube-private-upload.yml` uploads only a release package with matching MP4 SHA-256, technical QA PASS, `approval.json`, and `human-review.json`. The upload script hard-codes YouTube privacy to `private`; it has no public or unlisted mode.

Before using it, configure these repository Actions secrets in GitHub Settings → Secrets and variables → Actions:
- `YOUTUBE_CLIENT_ID`
- `YOUTUBE_CLIENT_SECRET`
- `YOUTUBE_REFRESH_TOKEN`

The Google OAuth consent must grant `https://www.googleapis.com/auth/youtube.upload`. Never paste credentials into issues, source files, workflow inputs, or chat. Dispatch the workflow with the exact release folder under `releases/`. It writes a `youtube-upload.json` receipt and leaves the video private. Public release remains a separate deliberate action after channel-level policy review. Upload automation does not guarantee monetization eligibility.
## Human-approved private upload automation

After a cloud render and technical QA PASS, the autonomous production workflow now creates a review issue containing the exact source run and artifact identifiers. A reviewer must download and watch the entire MP4, verify every claim against the source dossier, check originality/viewer value and commercial asset rights, and set the explicit made-for-kids classification.

Only after that review should a human edit the issue marker to exactly `true` or `false` and apply the `youtube-private-approved` label. The issue-triggered workflow checks the label, rejects bot approvals, verifies that the referenced source run is the successful Wealth Factory autonomous workflow, downloads the exact artifact, checks the QA score and MP4 SHA-256, requires explicit made-for-kids and realistic altered/synthetic-media declarations, builds a one-time release package, and uploads it to YouTube as PRIVATE. The uploader sets YouTube's `status.containsSyntheticMedia` field and verifies that the API echoes the requested declaration. Repeated approvals cannot create a second package for the same issue.

The workflow requires the repository Actions secrets `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, and `YOUTUBE_REFRESH_TOKEN`, plus YouTube Data API OAuth permission `youtube.upload`. Missing credentials or any failed check blocks upload. This is a private staging upload, not a public release. Public publishing remains intentionally disabled. A private upload and passing technical QA do not guarantee YPP or ad-suitability approval.
