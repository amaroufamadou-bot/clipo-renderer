# YouTube private-upload OAuth setup

This setup enables the existing GitHub Actions uploader to upload an already-reviewed release as **PRIVATE**. It does not authorize public publishing and does not bypass the human-review gate.

## What is already in the repository

- `.github/workflows/human-approved-youtube-upload.yml` runs only when the `youtube-private-approved` label is applied to an eligible open review issue by the configured approver.
- `scripts/youtube_private_upload.py` uses the narrow OAuth scope `https://www.googleapis.com/auth/youtube.upload` and explicitly sends `status.privacyStatus = private`.
- The workflow expects three Actions secrets and one Actions variable.

Important: do not apply the upload label to an editorial-approval issue. The current workflow accepts only an issue whose title starts with `Human review required: video #` and whose body contains canonical production-run and artifact markers. Issue #18 is an editorial approval record, not an upload-ready review issue.

## 1. Configure Google Cloud

1. Open [Google Cloud Console](https://console.cloud.google.com/).
2. Create or select a dedicated project for Wealth Factory.
3. Enable **YouTube Data API v3** in APIs & Services → Library.
4. Configure the OAuth consent screen and add the Google account that owns the target YouTube channel as a test user if the app remains in Testing.
5. Create an OAuth 2.0 Client ID. Use a client type and redirect URI appropriate to the OAuth flow you choose. Never commit the downloaded client-secret JSON to this repository.
6. Request only this scope: `https://www.googleapis.com/auth/youtube.upload`.
7. Complete the authorization as the Google account that owns the intended YouTube channel and obtain an offline refresh token (`access_type=offline`). Confirm the account/channel shown by Google before granting access.

Google's OAuth flow is required for uploads; an API key alone cannot authorize channel uploads. If the OAuth consent screen is left in Testing mode, Google may issue refresh tokens that expire after seven days for scopes beyond basic identity. Complete the appropriate production/verification setup for a durable integration, and check Google's current requirements before relying on long-lived automation.

Official references:
- [YouTube API authorization](https://developers.google.com/youtube/data/guides/authentication)
- [YouTube video upload](https://developers.google.com/youtube/data/guides/uploading_a_video)
- [Google OAuth 2.0 web-server flow](https://developers.google.com/identity/protocols/oauth2/web-server)

## 2. Add GitHub Actions secrets

In the repository, open Settings → Secrets and variables → Actions → New repository secret. Add:

| Secret name | Value |
|---|---|
| `YOUTUBE_CLIENT_ID` | OAuth client ID from Google Cloud |
| `YOUTUBE_CLIENT_SECRET` | OAuth client secret from Google Cloud |
| `YOUTUBE_REFRESH_TOKEN` | Refresh token obtained after the channel owner grants consent |

Do not paste any of these values into an issue, pull request, chat, source file, workflow log, or commit. Do not send them to an assistant.

## 3. Add the approver variable

In Settings → Secrets and variables → Actions → Variables → New repository variable, add:

- Name: `WEALTH_FACTORY_APPROVER`
- Value: `amaroufamadou-bot`

The value must exactly match the GitHub account that applies the approval label. Keep the approver account protected with strong authentication and two-factor authentication.

## 4. Verify configuration without publishing

- Check that the four names above exist in the repository Actions settings. GitHub does not reveal secret values after saving.
- Do not test by applying `youtube-private-approved` to an editorial issue.
- First produce a valid human-review issue from a successful Wealth Factory production run, inspect the complete MP4 and evidence, and confirm the exact metadata and disclosure fields.
- Only then may the channel owner separately approve a private upload by applying the label to that eligible review issue.
- After upload, verify the receipt and confirm YouTube reports the video as PRIVATE.

## Safety boundary

A private upload is not a public release, but it is still an external account action. This workflow must remain gated by a separate human review and a separate explicit upload approval. No automated process can guarantee monetization eligibility.
