#!/usr/bin/env python3
"""One-time OAuth bootstrap for Wealth Factory YouTube APIs."""
import json
from pathlib import Path
from google_auth_oauthlib.flow import InstalledAppFlow
SCOPES = ["https://www.googleapis.com/auth/youtube", "https://www.googleapis.com/auth/youtube.readonly", "https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/yt-analytics.readonly", "https://www.googleapis.com/auth/yt-analytics-monetary.readonly"]
flow = InstalledAppFlow.from_client_secrets_file("client_secret.json", SCOPES)
creds = flow.run_local_server(host="localhost", port=0, access_type="offline", prompt="consent")
data = json.loads(creds.to_json())
if not data.get("refresh_token"):
    raise SystemExit("No refresh token returned; revoke app access and retry with consent.")
Path("youtube-token.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
print("Created youtube-token.json. Never commit or share it; store refresh_token as GitHub secret YOUTUBE_REFRESH_TOKEN.")
