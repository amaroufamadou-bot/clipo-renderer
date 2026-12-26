#!/usr/bin/env python3
"""Download GitHub Actions MP4 artifacts and upload them to YouTube as private videos."""
import argparse, json, os, sys, tempfile, zipfile
from pathlib import Path
import requests
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

def download_artifact(artifact_id: str, dest: Path, token: str):
    url = f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts/{artifact_id}/zip"
    r = requests.get(url, headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}, stream=True, timeout=180)
    r.raise_for_status()
    with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tmp:
        for chunk in r.iter_content(1024 * 1024):
            if chunk:
                tmp.write(chunk)
        zip_path = Path(tmp.name)
    try:
        with zipfile.ZipFile(zip_path) as z:
            base = dest.resolve()
            for member in z.infolist():
                target = (dest / member.filename).resolve()
                if target != base and base not in target.parents:
                    raise RuntimeError("Artifact contains an unsafe archive path")
            z.extractall(dest)
    finally:
        zip_path.unlink(missing_ok=True)
    videos = sorted(dest.rglob("*.mp4"))
    if len(videos) != 1:
        raise RuntimeError(f"Artifact {artifact_id}: expected exactly one MP4, found {len(videos)}")
    return videos[0]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--manifest", required=True)
    args = p.parse_args()
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    if not isinstance(manifest, list) or not manifest:
        raise ValueError("The manifest must be a non-empty JSON array.")
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
        scopes=SCOPES,
    )
    youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)
    github_token = os.environ["GITHUB_TOKEN"]
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        for i, item in enumerate(manifest, 1):
            required = {"artifact_id", "title", "description"}
            missing = required - item.keys()
            if missing:
                raise ValueError(f"Manifest item {i} missing: {', '.join(sorted(missing))}")
            work = root / str(item["artifact_id"])
            work.mkdir()
            video = download_artifact(str(item["artifact_id"]), work, github_token)
            body = {
                "snippet": {
                    "title": item["title"][:100],
                    "description": item["description"],
                    "tags": item.get("tags", []),
                    "categoryId": str(item.get("category_id", "27")),
                },
                "status": {
                    "privacyStatus": "private",
                    "selfDeclaredMadeForKids": False,
                    "containsSyntheticMedia": bool(item.get("contains_synthetic_media", False)),
                },
            }
            media = MediaFileUpload(str(video), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
            request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
            response = None
            while response is None:
                _, response = request.next_chunk()
            video_id = response["id"]
            print(f"UPLOADED_PRIVATE: {item['title']} | https://www.youtube.com/watch?v={video_id}", flush=True)

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"UPLOAD_FAILED: {exc}", file=sys.stderr)
        raise
