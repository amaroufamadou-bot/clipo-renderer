# Wealth Factory publication policy

This policy is mandatory for every workflow and script in this repository.

## Authorization boundary

- Wealth Factory is authorized to research topics, draft scripts, validate sources, render videos, run quality checks, and retain review candidates in GitHub without requesting per-run permission.
- A successful render or QA result is **not** permission to publish.
- No workflow may make a video public, unlisted, premiere it, schedule it, or publish it to YouTube or another external platform without separate, explicit approval from the channel owner for that exact video.
- Approval must identify the exact rendered MP4 by SHA-256 and the final metadata. Any change to the video or publication metadata invalidates the approval.
- Silence, a successful workflow, an issue being created, a GitHub Release, or a generic project-level authorization must never be treated as publication approval.

## Permitted storage and review

- GitHub Actions artifacts may store render outputs for review.
- GitHub Releases containing candidate videos must remain **draft** releases.
- Review-ready videos must be clearly marked **NOT PUBLISHED — HUMAN REVIEW REQUIRED**.
- The Wealth Factory website may display review candidates from the project's authorized video library; this is not publication to a public video platform.

## YouTube staging

The optional `human-approved-youtube-upload.yml` workflow is a private-staging path only:
- It requires the exact `youtube-private-approved` label on an open Wealth Factory review issue.
- The label must be applied by the account configured in the repository variable `WEALTH_FACTORY_APPROVER`.
- The upload script hard-codes `privacyStatus=private` and verifies that YouTube confirms private visibility.
- This private staging step does **not** grant permission to make the video public or unlisted.
- If the approver variable is missing or the sender does not match, the workflow must fail closed.

## Public publication

There is no automatic public-publication workflow. Do not add one, change a draft release to a published release, or change YouTube visibility to public/unlisted unless the channel owner explicitly approves publication of that exact video. Keep this boundary in place when extending automation.

## Required checks for changes

Any change to publication-related workflows or scripts must preserve:
1. unattended generation and technical QA;
2. a durable human-review handoff;
3. no automatic public or unlisted publication;
4. exact-video approval before any platform upload;
5. private-only behavior for the existing YouTube staging workflow.
