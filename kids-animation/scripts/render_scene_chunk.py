#!/usr/bin/env python3
"""Render one independently renderable scene from the Léo & Mia episode.

The workflow runs this script in a six-way GitHub Actions matrix. Audio timing is
shifted to the local scene timeline so dialogue mouth cues remain aligned.
"""
import argparse
import json
import subprocess
import time
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--scene-index", type=int, required=True)
p.add_argument("--fps", type=int, default=12)
p.add_argument("--blender", default="/opt/blender/blender")
p.add_argument("--output", required=True)
a = p.parse_args()

story_path = Path("kids-animation/examples/leo-mia-first-episode.json")
story = json.loads(story_path.read_text(encoding="utf-8"))
scenes = story["scenes"]
if not 0 <= a.scene_index < len(scenes):
    raise SystemExit(f"Invalid scene index {a.scene_index}; story has {len(scenes)} scenes.")

offset = sum(int(s["duration_seconds"]) for s in scenes[:a.scene_index])
scene_data = dict(story)
scene_data["scenes"] = [scenes[a.scene_index]]
scene_data["duration_seconds"] = int(scenes[a.scene_index]["duration_seconds"])
scene_file = Path(f"scene-{a.scene_index}.json")
scene_file.write_text(json.dumps(scene_data, ensure_ascii=False), encoding="utf-8")

timing_path = Path("leo-mia-dialogue-timing.json")
if timing_path.exists():
    events = json.loads(timing_path.read_text(encoding="utf-8"))
    local_events = []
    end = offset + scene_data["duration_seconds"]
    for event in events:
        start_s = float(event.get("start_seconds", 0))
        end_s = float(event.get("end_seconds", 0))
        if end_s > offset and start_s < end:
            item = dict(event)
            item["start_seconds"] = max(0.0, start_s - offset)
            item["end_seconds"] = min(float(scene_data["duration_seconds"]), end_s - offset)
            local_events.append(item)
    timing_path.write_text(json.dumps(local_events), encoding="utf-8")

cmd = [
    a.blender, "-b", "-noaudio", "-P", "kids-animation/render_story_3d.py", "--",
    str(scene_file), "--output", a.output, "--fps", str(a.fps), "--allow-short-render"
]
print("Rendering scene", a.scene_index, "at story offset", offset, "seconds", flush=True)
started = time.perf_counter()
subprocess.run(cmd, check=True)
print(f"SCENE_RENDER_SECONDS={time.perf_counter()-started:.1f}", flush=True)
out = Path(a.output)
if not out.is_file() or out.stat().st_size < 100_000:
    raise SystemExit("Scene render is missing or unexpectedly small.")