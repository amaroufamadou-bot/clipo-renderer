#!/usr/bin/env python3
"""Validate the approved Wealth Factory character visual manifest and assets."""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path
from PIL import Image

def load_manifest(path: Path) -> dict:
    data=json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or data.get("project") != "Wealth Factory":
        raise ValueError("Unsupported or invalid character visual manifest")
    characters=data.get("characters")
    if not isinstance(characters,dict) or data.get("production_main_character") not in characters:
        raise ValueError("Character registry or production main character is missing")
    main=data["production_main_character"]
    if not characters[main].get("production_enabled"):
        raise ValueError("Main character must remain production-enabled")
    for name,entry in characters.items():
        if name != main and entry.get("production_enabled") is not False:
            raise ValueError(f"Secondary character {name} must remain disabled until visual approval")
        if name != main and entry.get("visual_status") != "awaiting_original_reference_asset":
            raise ValueError(f"Secondary character {name} has an unverified visual status")
    return data

def validate_pose(path: Path, min_width: int, min_height: int) -> dict:
    if not path.is_file():
        raise ValueError(f"Required approved pose is missing: {path}")
    if path.stat().st_size < 10_000:
        raise ValueError(f"Pose file is suspiciously small: {path}")
    with Image.open(path) as im:
        im.load()
        if im.format != "WEBP":
            raise ValueError(f"Expected WEBP pose asset: {path}")
        if im.width < min_width or im.height < min_height:
            raise ValueError(f"Pose resolution below {min_width}x{min_height}: {path} ({im.size})")
        if "A" not in im.getbands():
            raise ValueError(f"Pose must preserve transparent alpha: {path}")
        alpha=im.getchannel("A")
        bbox=alpha.getbbox()
        if bbox is None:
            raise ValueError(f"Pose is fully transparent: {path}")
        if bbox[2]-bbox[0] < im.width*0.15 or bbox[3]-bbox[1] < im.height*0.30:
            raise ValueError(f"Pose alpha bounds are implausibly small: {path}")
        return {"path":str(path),"size":[im.width,im.height],"alpha_bbox":list(bbox),"sha256":hashlib.sha256(path.read_bytes()).hexdigest()}

def validate_assets(root: Path, manifest: dict) -> list[dict]:
    spec=manifest["animation_qa"]
    main=manifest["characters"][manifest["production_main_character"]]
    results=[]
    hashes=set()
    for rel in main["required_pose_assets"]:
        result=validate_pose(root/main["asset_root"]/rel,spec["min_width"],spec["min_height"])
        if result["sha256"] in hashes:
            raise ValueError("Duplicate official pose files detected")
        hashes.add(result["sha256"])
        results.append(result)
    return results

def main() -> int:
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument("--manifest-only",action="store_true")
    args=parser.parse_args()
    manifest=load_manifest(args.root/"config/character-visuals.json")
    print("VISUAL MANIFEST: PASS")
    if not args.manifest_only:
        results=validate_assets(args.root,manifest)
        print(json.dumps(results,indent=2))
        print(f"APPROVED HD POSE ASSETS: PASS ({len(results)}/{len(results)})")
    secondary=[name for name,entry in manifest["characters"].items() if name != manifest["production_main_character"]]
    print("SECONDARY CHARACTERS: TEST-ONLY / ORIGINAL VISUAL REFERENCES REQUIRED: "+", ".join(secondary))
    print("FACE RIG / LIP SYNC: NOT CLAIMED AS COMPLETE")
    return 0

if __name__=="__main__":
    try: raise SystemExit(main())
    except (OSError,ValueError,json.JSONDecodeError) as exc:
        raise SystemExit(f"CHARACTER VISUAL QA BLOCKED: {exc}")
