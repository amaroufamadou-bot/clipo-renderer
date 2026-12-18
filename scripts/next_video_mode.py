#!/usr/bin/env python3
"""Print the next Wealth Factory creative mode from the published-video counter."""
from __future__ import annotations
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from wealth_factory.cadence import next_video_assignment

def main() -> int:
    config = json.loads((ROOT / "config" / "video-cadence.json").read_text(encoding="utf-8"))
    assignment = next_video_assignment(config["published_video_count"])
    print(json.dumps(assignment, indent=2))
    if assignment["creative_mode"] == "EXPERIMENTAL":
        print("EXPERIMENT REQUIRED: change the narrative structure and/or visual language; do not reuse the standard template.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
