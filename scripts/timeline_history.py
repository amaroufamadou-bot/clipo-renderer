"""Persistent undo/redo history for non-destructive timeline ordering edits."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

HISTORY_NAME = ".timeline-history.json"
MAX_HISTORY = 50


def empty_history() -> dict[str, Any]:
    return {"version": 1, "undo": [], "redo": []}


def validate_snapshot(snapshot: Any) -> dict[str, Any]:
    if not isinstance(snapshot, dict):
        raise ValueError("Timeline history snapshot must be an object.")
    manifest = snapshot.get("scene_manifest")
    subtitles = snapshot.get("subtitles_srt")
    if not isinstance(manifest, list) or not manifest or not isinstance(subtitles, str):
        raise ValueError("Timeline history snapshot is incomplete.")
    ids = [str(x.get("scene_id", "")) for x in manifest if isinstance(x, dict)]
    if len(ids) != len(manifest) or any(not x for x in ids) or len(set(ids)) != len(ids):
        raise ValueError("Timeline history snapshot has invalid scene IDs.")
    return {"scene_manifest": manifest, "subtitles_srt": subtitles}


def load_history(folder: Path) -> dict[str, Any]:
    path = folder / HISTORY_NAME
    if not path.exists():
        return empty_history()
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError("Unsupported timeline history version.")
    for key in ("undo", "redo"):
        stack = data.get(key)
        if not isinstance(stack, list):
            raise ValueError("Corrupt timeline history stack.")
        data[key] = [validate_snapshot(x) for x in stack[-MAX_HISTORY:]]
    return {"version": 1, "undo": data["undo"], "redo": data["redo"]}


def save_history(folder: Path, history: dict[str, Any]) -> None:
    normalized = {
        "version": 1,
        "undo": [validate_snapshot(x) for x in history.get("undo", [])][-MAX_HISTORY:],
        "redo": [validate_snapshot(x) for x in history.get("redo", [])][-MAX_HISTORY:],
    }
    target = folder / HISTORY_NAME
    temporary = target.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(normalized, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(target)


def record_change(history: dict[str, Any], before: dict[str, Any]) -> dict[str, Any]:
    updated = {
        "version": 1,
        "undo": list(history.get("undo", [])) + [validate_snapshot(before)],
        "redo": [],
    }
    updated["undo"] = updated["undo"][-MAX_HISTORY:]
    return updated


def transition(history: dict[str, Any], direction: str, current: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    if direction not in {"undo", "redo"}:
        raise ValueError("History direction must be undo or redo.")
    source = list(history.get(direction, []))
    if not source:
        raise ValueError(f"No timeline action to {direction}.")
    target = validate_snapshot(source.pop())
    opposite = "redo" if direction == "undo" else "undo"
    updated = {"version": 1, "undo": list(history.get("undo", [])), "redo": list(history.get("redo", []))}
    updated[direction] = source
    updated[opposite] = (updated[opposite] + [validate_snapshot(current)])[-MAX_HISTORY:]
    return target, updated
