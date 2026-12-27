# Wealth Factory YouTube API

## Google Cloud OAuth setup
1. Create/select a Google Cloud project and enable YouTube Data API v3 and YouTube Analytics API.
2. Configure the OAuth consent screen; add amarouf.amadou@gmail.com as a test user while the app is in Testing.
3. Create an OAuth client ID of type Desktop app and download its JSON as client_secret.json in the repository root on a trusted computer.
4. Install Python 3.11+ and run: pip install google-auth-oauthlib google-auth google-api-python-client
5. Run: python scripts/youtube_oauth_setup.py
6. Sign in as amarouf.amadou@gmail.com and approve the requested scopes. The script creates youtube-token.json.
7. Never commit or share client_secret.json or youtube-token.json. Copy values into GitHub Actions secrets only.

Requested scopes: youtube, youtube.readonly, youtube.upload, yt-analytics.readonly, yt-analytics-monetary.readonly. The monetary scope allows estimated revenue reports. Google may require OAuth verification depending on app status and usage. Testing-mode refresh tokens for non-basic scopes can expire after seven days; consult Google's current OAuth rules and reauthorize or complete verification as required.

## GitHub Actions secrets
Repository Settings > Secrets and variables > Actions > New repository secret:
- YOUTUBE_CLIENT_ID = OAuth client ID
- YOUTUBE_CLIENT_SECRET = OAuth client secret
- YOUTUBE_REFRESH_TOKEN = refresh_token value from youtube-token.json

Do not put credentials in source code, workflow inputs, artifacts, or chat. Revoke/rotate them if exposed.

## Workflows
- Wealth Factory - YouTube Analytics: manually run from Actions. Checks that OAuth resolves to channel UCxIYCYHHdeGSRkvYWPvHlbg, fetches channel totals, daily watch/engagement metrics and estimated revenue when available, and saves a JSON artifact for 14 days.
- Upload Wealth Factory videos to YouTube (private): existing manual upload workflow; uploads as private. No automatic public publishing is enabled.

OAuth consent is mandatory. API quota and YouTube channel limits still apply. Estimated revenue and analytics may be delayed and may differ from realtime Studio data.
