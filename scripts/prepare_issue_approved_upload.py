#!/usr/bin/env python3
"""Turn an explicitly human-approved QA artifact into a private-upload package."""
from __future__ import annotations
import argparse, datetime as dt, hashlib, json, shutil
from pathlib import Path

def digest(path: Path) -> str:
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def main() -> int:
    p=argparse.ArgumentParser()
    p.add_argument("--event",type=Path,required=True); p.add_argument("--artifact-root",type=Path,required=True)
    p.add_argument("--release-root",type=Path,required=True); p.add_argument("--reviewer",required=True)
    a=p.parse_args()
    event=json.loads(a.event.read_text(encoding="utf-8")); issue=event.get("issue",{}); label=event.get("label",{})
    if label.get("name")!="youtube-private-approved": raise SystemExit("BLOCKED: required approval label missing.")
    if issue.get("state")!="open" or not str(issue.get("title","")).startswith("Human review required: video #"): raise SystemExit("BLOCKED: this is not an open Wealth Factory review issue.")
    if event.get("sender",{}).get("type")=="Bot" or not a.reviewer.strip(): raise SystemExit("BLOCKED: approval must be made by a human GitHub account.")
    body=str(issue.get("body","")); run_marker="<!-- wf-run-id:"; artifact_marker="<!-- wf-artifact:"
    def marker_value(marker):
        start=body.find(marker)
        if start<0: raise ValueError("Missing canonical marker "+marker)
        start+=len(marker); end=body.find(" -->",start)
        if end<0: raise ValueError("Malformed canonical marker "+marker)
        return body[start:end].strip()
    run_id=marker_value(run_marker); artifact=marker_value(artifact_marker)
    made_for_kids=marker_value("<!-- wf-made-for-kids:")
    contains_synthetic_media=marker_value("<!-- wf-contains-synthetic-media:")
    if made_for_kids not in ("true","false"): raise SystemExit("BLOCKED: reviewer must set wf-made-for-kids to exactly true or false before approval.")
    if contains_synthetic_media not in ("true","false"): raise SystemExit("BLOCKED: reviewer must set wf-contains-synthetic-media to exactly true or false before approval.")
    if not run_id.isdigit() or not artifact.startswith("wealth-factory-episode-"): raise SystemExit("BLOCKED: invalid workflow run or artifact reference.")
    root=a.artifact_root.resolve(); matches=list(root.rglob("clipo-video.mp4"))
    if len(matches)!=1: raise SystemExit(f"BLOCKED: expected exactly one rendered MP4 in artifact, found {len(matches)}.")
    source=matches[0].parent
    required=("metadata.json","verification-report.json","verification-contact-sheet.jpg")
    missing=[x for x in required if not (source/x).is_file()]
    if missing: raise SystemExit("BLOCKED: artifact is incomplete: "+", ".join(missing))
    qa=json.loads((source/"verification-report.json").read_text(encoding="utf-8"))
    video=source/"clipo-video.mp4"; video_hash=digest(video)
    if qa.get("status")!="PASS" or not isinstance(qa.get("score"),(int,float)) or isinstance(qa.get("score"),bool) or qa["score"]<78: raise SystemExit("BLOCKED: technical QA did not pass threshold.")
    if qa.get("video_sha256")!=video_hash: raise SystemExit("BLOCKED: QA report does not match artifact MP4.")
    metadata=json.loads((source/"metadata.json").read_text(encoding="utf-8"))
    metadata["made_for_kids"] = made_for_kids == "true"
    metadata["contains_synthetic_media"] = contains_synthetic_media == "true"
    if not str(metadata.get("title","")).strip(): raise SystemExit("BLOCKED: video title missing.")
    dest_root=a.release_root.resolve(); dest_root.mkdir(parents=True,exist_ok=True)
    slug="issue-"+str(issue.get("number",""))
    dest=dest_root/slug
    if dest.exists(): raise SystemExit("BLOCKED: release package already exists; duplicate upload prevented.")
    dest.mkdir()
    for name in ("clipo-video.mp4",)+required+("subtitles.srt","credits.txt"):
        if (source/name).is_file(): shutil.copy2(source/name,dest/name)
    metadata_path=dest/"metadata.json"
    metadata_path.write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    metadata_hash=digest(metadata_path)
    now=dt.datetime.now(dt.timezone.utc).isoformat()
    (dest/"approval.json").write_text(json.dumps({"technical_qa":"PASS","score":qa["score"],"video_sha256":video_hash,"metadata_sha256":metadata_hash,"reviewer":a.reviewer,"reviewed_at":now,"approved_via":"human GitHub issue label","source_run_id":run_id,"source_artifact":artifact},indent=2)+"\n",encoding="utf-8")
    (dest/"human-review.json").write_text(json.dumps({"approved":True,"reviewer":a.reviewer,"reviewed_at":now,"video_sha256":video_hash,"metadata_sha256":metadata_hash,"confirmation":"Reviewer applied youtube-private-approved to the Wealth Factory review issue after reviewing the complete video and source dossier."},indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"release_path":str(dest),"video_sha256":video_hash,"source_run_id":run_id,"artifact":artifact},indent=2))
    return 0
if __name__=="__main__": raise SystemExit(main())