#!/usr/bin/env python3
"""Minimal MCP stdio server exposing Clipo's verified local and cloud workflows."""
from __future__ import annotations

import contextlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.clipo_cli import submit_longform  # noqa: E402


TOOLS = [
    {
        "name": "clipo_render_longform",
        "description": "Render a brand-neutral 3–10 minute 16:9 French MP4 locally. Requires the VoxCPM2 CPU dependencies and a 450–1500 word script file.",
        "inputSchema": {"type": "object", "properties": {
            "title": {"type": "string", "minLength": 1, "maxLength": 100},
            "script_path": {"type": "string"},
            "output_path": {"type": "string"},
            "visual_style": {"type": "string", "enum": ["editorial", "illustration", "archive", "storytelling", "minimal"]},
            "voice_direction": {"type": "string", "enum": ["documentary", "pedagogical", "dynamic", "neutral"]},
        }, "required": ["title", "script_path"]},
    },
    {
        "name": "clipo_package_video",
        "description": "Create review-only platform packages for a verified MP4 and SRT. Does not upload or publish.",
        "inputSchema": {"type": "object", "properties": {
            "video_path": {"type": "string"}, "subtitles_path": {"type": "string"},
            "output_path": {"type": "string"}, "title": {"type": "string"},
            "caption": {"type": "string"}, "hashtags": {"type": "array", "items": {"type": "string"}},
            "disclosure": {"type": "string"}, "aspect": {"type": "string", "enum": ["portrait", "landscape"]},
        }, "required": ["video_path", "subtitles_path", "output_path", "title", "caption"]},
    },
    {
        "name": "clipo_plan_series",
        "description": "Plan a recurring Clipo series in local SQLite history and export an importable ICS calendar. Episodes remain planned and unpublished.",
        "inputSchema": {"type": "object", "properties": {
            "series_name": {"type": "string"}, "project_id": {"type": "string"},
            "topics": {"type": "array", "items": {"type": "string"}, "minItems": 3, "maxItems": 100},
            "start_date": {"type": "string", "description": "YYYY-MM-DD"},
            "cadence_days": {"type": "integer", "minimum": 1, "maximum": 365},
            "format": {"type": "string", "enum": ["SHORT", "LONG"]},
            "db_path": {"type": "string"}, "ics_output": {"type": "string"},
        }, "required": ["series_name", "project_id", "topics", "start_date"]},
    },
    {
        "name": "clipo_submit_longform",
        "description": "Submit a 450–1500 word script to the authenticated Clipo cloud renderer. Requires CLIPO_API_URL, CLIPO_ACCESS_TOKEN, CLIPO_WORKSPACE_ID and CLIPO_PROJECT_ID environment variables. Creates a private review job only.",
        "inputSchema": {"type": "object", "properties": {
            "title": {"type": "string", "minLength": 1, "maxLength": 100},
            "script_text": {"type": "string", "minLength": 1, "maxLength": 60000},
            "visual_style": {"type": "string", "enum": ["editorial", "illustration", "archive", "storytelling", "minimal"]},
            "voice_direction": {"type": "string", "enum": ["documentary", "pedagogical", "dynamic", "neutral"]},
        }, "required": ["title", "script_text"]},
    },
]


def call_tool(name: str, args: dict) -> dict:
    if name == "clipo_render_longform":
        from scripts.clipo_longform import render
        script = Path(args["script_path"])
        output = Path(args.get("output_path", "longform-output"))
        with contextlib.redirect_stdout(sys.stderr):
            return render(args["title"], script, output, None, args.get("visual_style", "editorial"), args.get("voice_direction", "documentary"))
    if name == "clipo_package_video":
        from scripts.platform_export import build_package
        return build_package(
            Path(args["video_path"]), Path(args["subtitles_path"]), Path(args["output_path"]),
            args["title"], args["caption"], args.get("hashtags", []),
            args.get("disclosure", ""), args.get("aspect", "portrait"),
        )
    if name == "clipo_plan_series":
        from scripts.clipo_series import plan_series, export_ical
        plan = plan_series(Path(args.get("db_path", "clipo-series.sqlite3")),
                           args["series_name"], args["project_id"], args["topics"],
                           args["start_date"], args.get("cadence_days", 2),
                           args.get("format", "SHORT"))
        if args.get("ics_output"):
            target = Path(args["ics_output"])
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(export_ical(plan), encoding="utf-8")
            plan["ics_output"] = str(target)
        return plan
    if name == "clipo_submit_longform":
        import os
        api_url = os.environ.get("CLIPO_API_URL", "").strip()
        if not api_url:
            raise ValueError("Set CLIPO_API_URL to the deployed /api/clipo-longform endpoint.")
        return submit_longform(api_url, args["title"], args["script_text"], args.get("voice_direction", "documentary"), args.get("visual_style", "editorial"))
    raise ValueError("Unknown Clipo MCP tool: " + name)


def response(message_id, result=None, error=None):
    item = {"jsonrpc": "2.0", "id": message_id}
    if error is not None:
        item["error"] = {"code": -32000, "message": str(error)}
    else:
        item["result"] = result
    sys.stdout.write(json.dumps(item, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def handle(message: dict) -> None:
    method = message.get("method")
    message_id = message.get("id")
    if method == "notifications/initialized":
        return
    if method == "initialize":
        response(message_id, {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "clipo", "version": "0.3.0"},
        })
        return
    if method == "ping":
        response(message_id, {})
        return
    if method == "tools/list":
        response(message_id, {"tools": TOOLS})
        return
    if method == "tools/call":
        params = message.get("params") or {}
        try:
            result = call_tool(params.get("name", ""), params.get("arguments") or {})
            response(message_id, {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}]})
        except Exception as exc:
            response(message_id, {"content": [{"type": "text", "text": str(exc)}], "isError": True})
        return
    if message_id is not None:
        response(message_id, error="Unsupported MCP method: " + str(method))


def main() -> None:
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            handle(json.loads(line))
        except Exception as exc:
            response(None, error="Invalid JSON-RPC message: " + str(exc))


if __name__ == "__main__":
    main()
