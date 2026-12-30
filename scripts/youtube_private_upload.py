#!/usr/bin/env python3
"""Upload an approved Wealth Factory release to YouTube as PRIVATE only."""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from wealth_factory.release_gate import validate_complete_release
def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""): digest.update(chunk)
    return digest.hexdigest()
def validate_release(release: Path, releases_root: Path | None = None):
    release = release.resolve(); root = (releases_root or (ROOT / "releases")).resolve()
    if root not in release.parents or not release.is_dir(): raise ValueError("Release must be an existing child of releases/.")
    required = ("clipo-video.mp4","metadata.json","verification-report.json","approval.json","human-review.json","source-brief.json")
    missing = [x for x in required if not (release/x).is_file()]
    if missing: raise ValueError("Release package incomplete: " + ", ".join(missing))
    approval=json.loads((release/"approval.json").read_text(encoding="utf-8")); review=json.loads((release/"human-review.json").read_text(encoding="utf-8"))
    qa=json.loads((release/"verification-report.json").read_text(encoding="utf-8")); metadata=json.loads((release/"metadata.json").read_text(encoding="utf-8")); brief=json.loads((release/"source-brief.json").read_text(encoding="utf-8"))
    video=release/"clipo-video.mp4"; digest=sha256(video)
    metadata_digest=sha256(release/"metadata.json")
    if any(x!=metadata_digest for x in (approval.get("metadata_sha256"),review.get("metadata_sha256"))): raise ValueError("Metadata SHA-256 mismatch; audience/disclosure fields or metadata changed after approval.")
    brief_digest=sha256(release/"source-brief.json")
    if any(x!=brief_digest for x in (approval.get("source_brief_sha256"),review.get("source_brief_sha256"))): raise ValueError("Source brief SHA-256 mismatch; editorial/rights declarations changed after approval.")
    blockers=validate_complete_release(brief, review.get("release_review"), digest)
    if blockers: raise ValueError("Mandatory editorial/rights/50-point release gate failed: " + "; ".join(blockers))
    if approval.get("technical_qa")!="PASS" or qa.get("status")!="PASS": raise ValueError("Technical QA did not PASS.")
    if not isinstance(approval.get("score"),(int,float)) or approval["score"]<78: raise ValueError("QA score below release threshold.")
    if any(x!=digest for x in (approval.get("video_sha256"),qa.get("video_sha256"),review.get("video_sha256"))): raise ValueError("MP4 SHA-256 mismatch.")
    if review.get("approved") is not True or not str(review.get("reviewer","")).strip() or not str(review.get("reviewed_at","")).strip(): raise ValueError("Human review approval is missing.")
    if approval.get("reviewer") != review.get("reviewer"): raise ValueError("Approver and human reviewer do not match.")
    if not str(metadata.get("title","")).strip(): raise ValueError("YouTube title missing from metadata.json.")
    if not isinstance(metadata.get("made_for_kids"), bool): raise ValueError("Explicit made_for_kids classification (true/false) is required.")
    if not isinstance(metadata.get("contains_synthetic_media"), bool): raise ValueError("Explicit contains_synthetic_media disclosure (true/false) is required.")
    return metadata, approval, video
def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--release-dir",required=True,type=Path); args=parser.parse_args()
    try:
        metadata,approval,video=validate_release(args.release_dir)
        client_id=os.environ.get("YOUTUBE_CLIENT_ID","").strip(); client_secret=os.environ.get("YOUTUBE_CLIENT_SECRET","").strip(); refresh=os.environ.get("YOUTUBE_REFRESH_TOKEN","").strip()
        if not all((client_id,client_secret,refresh)): raise ValueError("Missing Actions secrets: YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN.")
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
        credentials=Credentials(token=None,refresh_token=refresh,token_uri="https://oauth2.googleapis.com/token",client_id=client_id,client_secret=client_secret,scopes=["https://www.googleapis.com/auth/youtube.upload"])
        youtube=build("youtube","v3",credentials=credentials,cache_discovery=False)
        description=str(metadata.get("description","")).strip() or "Original Wealth Factory educational video. Private upload pending final channel-owner review."
        tags=metadata.get("tags",[]); tags=tags if isinstance(tags,list) else []
        body={"snippet":{"title":str(metadata["title"]).strip()[:100],"description":description[:5000],"tags":[str(t)[:100] for t in tags[:20]],"categoryId":"27","defaultLanguage":str(metadata.get("default_language","fr"))},"status":{"privacyStatus":"private","selfDeclaredMadeForKids":metadata["made_for_kids"],"containsSyntheticMedia":metadata["contains_synthetic_media"]}}
        request=youtube.videos().insert(part="snippet,status",body=body,media_body=MediaFileUpload(str(video),mimetype="video/mp4",chunksize=8*1024*1024,resumable=True))
        response=None
        while response is None: _,response=request.next_chunk()
        if response.get("status",{}).get("privacyStatus")!="private": raise ValueError("YouTube did not confirm private privacy status.")
        if response.get("status",{}).get("selfDeclaredMadeForKids") is not metadata["made_for_kids"]: raise ValueError("YouTube did not confirm the requested made-for-kids classification.")
        if response.get("status",{}).get("containsSyntheticMedia") is not metadata["contains_synthetic_media"]: raise ValueError("YouTube did not confirm the requested altered/synthetic media disclosure.")
        receipt={"youtube_video_id":response["id"],"privacy_status":"private","uploaded_at":dt.datetime.now(dt.timezone.utc).isoformat(),"video_sha256":sha256(video),"human_reviewer":approval["reviewer"],"publication":"PRIVATE — not publicly published"}
        (args.release_dir.resolve()/"youtube-upload.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
        print(json.dumps(receipt,indent=2)); return 0
    except Exception as exc:
        print("PRIVATE YOUTUBE UPLOAD BLOCKED: "+str(exc),file=sys.stderr); return 2
if __name__=="__main__": raise SystemExit(main())