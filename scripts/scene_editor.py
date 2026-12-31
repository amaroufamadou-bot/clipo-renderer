#!/usr/bin/env python3
"""Loopback-only browser UI for reviewing and regenerating Wealth Factory scenes."""
from __future__ import annotations

import argparse
import html
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import zipfile
from email.parser import BytesParser
from email.policy import default
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.regenerate_scene import regenerate, reassemble, safe_asset, validate_audio_mix, validate_episode_assets
from scripts.platform_export import build_package
from scripts.timeline_history import load_history, record_change, save_history, transition


MAX_UPLOAD_BYTES = 20 * 1024 * 1024
ALLOWED_UPLOADS = {".png", ".jpg", ".jpeg", ".webp"}
ALLOWED_AUDIO_PREVIEWS = {".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac"}


def parse_multipart(content_type: str, body: bytes) -> tuple[dict[str, str], tuple[str, bytes] | None]:
    if len(body) > MAX_UPLOAD_BYTES:
        raise ValueError("Upload exceeds the 20 MB limit.")
    if not content_type.lower().startswith("multipart/form-data;"):
        raise ValueError("Expected a multipart form submission.")
    envelope = (
        b"Content-Type: " + content_type.encode("ascii", "strict")
        + b"\r\nMIME-Version: 1.0\r\n\r\n" + body
    )
    message = BytesParser(policy=default).parsebytes(envelope)
    if not message.is_multipart():
        raise ValueError("Malformed multipart form.")
    fields: dict[str, str] = {}
    upload = None
    for part in message.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if not name:
            continue
        payload = part.get_payload(decode=True) or b""
        filename = part.get_filename()
        if filename:
            if name not in {"visual", "music"}:
                raise ValueError("Unexpected uploaded file field.")
            upload = (Path(filename).name, payload)
        else:
            fields[name] = payload.decode(part.get_content_charset() or "utf-8", "strict")
    return fields, upload


def load_episode(folder: Path) -> tuple[dict, list[dict]]:
    metadata = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
    manifest = metadata.get("scene_manifest")
    if not isinstance(manifest, list) or not manifest:
        raise ValueError("This episode has no editable scene manifest.")
    validate_episode_assets(folder, manifest)
    return metadata, manifest


def srt_timestamp(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def reorder_srt(raw: str, original_manifest: list[dict], ordered_manifest: list[dict]) -> str:
    """Move subtitle blocks with their scene; reject blocks crossing scene boundaries."""
    pattern = re.compile(r"(\d{2}:\d{2}:\d{2},\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2},\d{3})")
    def seconds(stamp: str) -> float:
        h, m, rest = stamp.split(":")
        sec, ms = rest.split(",")
        return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000
    bounds, cursor = [], 0.0
    for scene in original_manifest:
        duration = float(scene["duration_seconds"])
        bounds.append((cursor, cursor + duration, scene["scene_id"]))
        cursor += duration
    grouped = {scene["scene_id"]: [] for scene in original_manifest}
    for block in re.split(r"\n\s*\n", raw.strip()):
        lines = block.splitlines()
        if len(lines) < 3:
            raise ValueError("Invalid SRT block; timeline reorder cancelled.")
        match = pattern.search(block)
        if not match:
            raise ValueError("Invalid SRT timestamp; timeline reorder cancelled.")
        start, end = map(seconds, match.groups())
        owners = [item for item in bounds if item[0] - 0.02 <= start < item[1] + 0.02]
        if len(owners) != 1 or end > owners[0][1] + 0.08:
            raise ValueError("A subtitle crosses a scene boundary; timeline reorder cancelled to prevent desynchronization.")
        scene_id = owners[0][2]
        grouped[scene_id].append((start - owners[0][0], end - owners[0][0], lines[2:]))
    output, offset, number = [], 0.0, 1
    for scene in ordered_manifest:
        for start, end, text_lines in grouped[scene["scene_id"]]:
            output.append(f"{number}\n{srt_timestamp(offset + start)} --> {srt_timestamp(offset + end)}\n" + "\n".join(text_lines))
            number += 1
        offset += float(scene["duration_seconds"])
    return "\n\n".join(output) + "\n"



def subtitles_by_scene(raw: str, manifest: list[dict]) -> dict[str, list[tuple[str, str]]]:
    """Return subtitle timecodes and text grouped by their owning timeline scene."""
    pattern = re.compile(r"^(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})$")
    def seconds(stamp: str) -> float:
        h, m, rest = stamp.split(":")
        sec, ms = rest.split(",")
        return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000
    grouped = {str(scene["scene_id"]): [] for scene in manifest}
    cursor = 0.0
    bounds = []
    for scene in manifest:
        duration = float(scene["duration_seconds"])
        bounds.append((cursor, cursor + duration, str(scene["scene_id"])))
        cursor += duration
    for block in re.split(r"\\n\\s*\\n", raw.strip()):
        lines = block.splitlines()
        if len(lines) < 3 or not lines[0].strip().isdigit():
            raise ValueError("Invalid SRT block; subtitle preview unavailable.")
        match = pattern.match(lines[1].strip())
        if not match:
            raise ValueError("Invalid SRT timestamp; subtitle preview unavailable.")
        start, end = map(seconds, match.groups())
        owners = [item for item in bounds if item[0] - 0.02 <= start < item[1] + 0.02]
        if len(owners) != 1 or end > owners[0][1] + 0.08:
            raise ValueError("Subtitle crosses a scene boundary; subtitle preview unavailable.")
        # SRT cue IDs are global; preserve them rather than restarting at each scene.
        cue_number = int(lines[0].strip())
        grouped[owners[0][2]].append((cue_number, f"{srt_timestamp(start)} → {srt_timestamp(end)}", "\\n".join(lines[2:])))
    return grouped



def edit_subtitle_caption(raw: str, cue_number: int, replacement: str) -> str:
    """Replace one SRT cue's text while preserving its timing and cue numbering."""
    if isinstance(cue_number, bool) or cue_number < 1:
        raise ValueError("Invalid subtitle cue number.")
    text = replacement.strip()
    if not text or len(text) > 180 or len(text.splitlines()) > 3:
        raise ValueError("Subtitle text must contain 1–180 characters on at most 3 lines.")
    blocks = re.split(r"\n\s*\n", raw.strip())
    matches = 0
    updated = []
    for block in blocks:
        lines = block.splitlines()
        if len(lines) < 3 or not lines[0].strip().isdigit():
            raise ValueError("Invalid SRT block; subtitle edit cancelled.")
        if int(lines[0].strip()) == cue_number:
            matches += 1
            if matches > 1:
                raise ValueError("Duplicate subtitle cue number; edit cancelled.")
            if not re.fullmatch(r"\d{2}:\d{2}:\d{2},\d{3}\s*-->\s*\d{2}:\d{2}:\d{2},\d{3}", lines[1].strip()):
                raise ValueError("Invalid SRT timestamp; subtitle edit cancelled.")
            lines = lines[:2] + text.splitlines()
        updated.append("\n".join(lines))
    if matches != 1:
        raise ValueError("Subtitle cue not found.")
    return "\n\n".join(updated) + "\n"


def ass_from_srt(raw: str) -> str:
    """Build the same portrait-safe ASS caption style used by the renderer."""
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,54,&H00F8F7F1,&H000000FF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,4,1,2,70,70,330,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    def stamp(value: str) -> str:
        hours, minutes, rest = value.split(":")
        seconds, millis = rest.split(",")
        return f"{int(hours)}:{minutes}:{seconds}.{int(millis)//10:02d}"
    events = []
    for block in re.split(r"\n\s*\n", raw.strip()):
        lines = block.splitlines()
        if len(lines) < 3 or not lines[0].strip().isdigit():
            raise ValueError("Invalid SRT block; cannot rebuild burned-in subtitles.")
        match = re.fullmatch(r"(\d{2}:\d{2}:\d{2},\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2},\d{3})", lines[1].strip())
        if not match:
            raise ValueError("Invalid SRT timestamp; cannot rebuild burned-in subtitles.")
        caption = " ".join(lines[2:]).replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")
        events.append(f"Dialogue: 0,{stamp(match.group(1))},{stamp(match.group(2))},Default,,0,0,0,,{caption}")
    return header + "\n".join(events) + "\n"

def reorder_manifest(manifest: list[dict], scene_id: str, direction: str) -> list[dict]:
    """Move one scene by one position without changing its assets or narration."""
    if direction not in {"up", "down"}:
        raise ValueError("Direction must be 'up' or 'down'.")
    updated = list(manifest)
    indices = [i for i, scene in enumerate(updated) if scene.get("scene_id") == scene_id]
    if len(indices) != 1:
        raise ValueError("Unknown or ambiguous scene ID.")
    index = indices[0]
    target = index - 1 if direction == "up" else index + 1
    if target < 0 or target >= len(updated):
        raise ValueError("Scene is already at that end of the timeline.")
    updated[index], updated[target] = updated[target], updated[index]
    return updated



def move_scene_before(manifest: list[dict], scene_id: str, target_scene_id: str, placement: str = "before") -> list[dict]:
    """Move a scene by drag-and-drop while retaining stable scene identities."""
    if placement not in {"before", "after"}:
        raise ValueError("Placement must be 'before' or 'after'.")
    ids = [str(scene.get("scene_id", "")) for scene in manifest]
    if ids.count(scene_id) != 1 or ids.count(target_scene_id) != 1:
        raise ValueError("Unknown or ambiguous scene ID.")
    if scene_id == target_scene_id:
        return list(manifest)
    updated = list(manifest)
    moving_index = ids.index(scene_id)
    moving = updated.pop(moving_index)
    target_index = next(i for i, scene in enumerate(updated) if scene.get("scene_id") == target_scene_id)
    if placement == "after":
        target_index += 1
    updated.insert(target_index, moving)
    return updated


def render_page(folder: Path, message: str = "", error: bool = False) -> str:
    metadata, manifest = load_episode(folder)
    timeline_history = load_history(folder)
    undo_disabled = "disabled" if not timeline_history["undo"] else ""
    redo_disabled = "disabled" if not timeline_history["redo"] else ""
    title = html.escape(str(metadata.get("title", "Wealth Factory episode")))
    notice = ""
    if message:
        cls = "error" if error else "success"
        notice = f'<p class="{cls}">{html.escape(message)}</p>'
    cards = []
    subtitle_tracks = subtitles_by_scene(safe_asset(folder, "subtitles.srt").read_text(encoding="utf-8"), manifest)
    total_duration = sum(float(scene.get("duration_seconds", 0)) for scene in manifest)
    audio_mix = metadata.get("audio_mix", {}) if isinstance(metadata.get("audio_mix", {}), dict) else {}
    try:
        music_gain, voice_gain = validate_audio_mix(
            audio_mix.get("music_gain", 0.055), audio_mix.get("voice_gain", 1.0)
        )
    except ValueError:
        music_gain, voice_gain = 0.055, 1.0
    music_available = (folder / "work" / "original-music-bed.wav").is_file()
    timeline_cursor = 0.0
    for scene in manifest:
        scene_id = html.escape(str(scene["scene_id"]))
        narration = html.escape(str(scene.get("narration", "")))
        role = html.escape(str(scene.get("role", "SCÈNE")))
        duration = float(scene.get("duration_seconds", 0))
        start_time = timeline_cursor
        timeline_cursor += duration
        visual_path = str(scene.get("source_visual_file", ""))
        visual_url = "/asset?path=" + quote(visual_path, safe="/")
        voice_path = str(scene.get("voice_file", ""))
        voice_url = "/asset?path=" + quote(voice_path, safe="/") if voice_path else ""
        caption_items = subtitle_tracks.get(str(scene["scene_id"]), [])
        caption_html = (
            '<div class="subtitle-track"><strong>SOUS-TITRES</strong>' + ''.join(
                f'<form class="caption-edit" action="/subtitles" method="post" enctype="multipart/form-data"><input type="hidden" name="cue_number" value="{cue_number}"><time>{html.escape(stamp)}</time><textarea name="caption" rows="2" maxlength="180" required>{html.escape(text)}</textarea><button type="submit">Enregistrer le sous-titre</button></form>' for cue_number, stamp, text in caption_items
            ) + '</div>' if caption_items else '<div class="subtitle-track unavailable">Aucun sous-titre sur cette scène</div>'
        )
        audio_preview = (
            f'<div class="audio-track"><span>NARRATION · {duration:.2f} s</span>'
            f'<audio controls preload="none" src="{voice_url}"></audio><button type="button" class="sync-audio" data-play-scene="{start_time:.3f}">Écouter la scène synchronisée</button></div>'
            if voice_url else '<div class="audio-track unavailable">Piste narration indisponible</div>'
        )
        suffix = Path(visual_path).suffix.lower()
        if suffix in {".mp4", ".webm", ".ogv"}:
            preview = f'<video class="preview" controls muted preload="metadata" src="{visual_url}"></video>'
        else:
            preview = f'<img class="preview" loading="lazy" src="{visual_url}" alt="Visuel de {scene_id}">'
        cards.append(f"""
        <article class="scene" draggable="true" data-scene-id="{scene_id}">
          <div class="scene-top"><strong>{len(cards)+1:02d} · {scene_id}</strong><span>{role} · {duration:.2f} s</span></div>
          <div class="timecode">Début : {srt_timestamp(start_time).replace(',', '.')} · Fin : {srt_timestamp(start_time + duration).replace(',', '.')}</div>
          <div class="timeline-track" role="img" aria-label="Durée de la scène : {duration:.2f} secondes"><span style="width:{(duration / total_duration * 100) if total_duration else 0:.2f}%"></span></div>
          <div class="timeline-controls">
            <button type="button" class="jump" data-seek="{start_time:.3f}" {'disabled' if not (folder / "clipo-video.mp4").is_file() else ''}>Voir dans le montage ↗</button>
            <form action="/reorder" method="post" enctype="multipart/form-data">
              <input type="hidden" name="scene_id" value="{scene_id}"><input type="hidden" name="direction" value="up">
              <button type="submit" {'disabled' if len(cards) == 0 else ''}>↑ Monter</button>
            </form>
            <form action="/reorder" method="post" enctype="multipart/form-data">
              <input type="hidden" name="scene_id" value="{scene_id}"><input type="hidden" name="direction" value="down">
              <button type="submit" {'disabled' if len(cards) == len(manifest)-1 else ''}>↓ Descendre</button>
            </form>
          </div>
          {preview}
          {audio_preview}
          {caption_html}
          <p class="narration">{narration}</p>
          <form action="/regenerate" method="post" enctype="multipart/form-data">
            <input type="hidden" name="scene_id" value="{scene_id}">
            <label>Mode de régénération
              <select name="mode">
                <option value="semantic">Récréer l'animation selon la narration</option>
                <option value="visual">Remplacer par une image</option>
              </select>
            </label>
            <label>Image de remplacement (facultative en mode animation)
              <input type="file" name="visual" accept=".png,.jpg,.jpeg,.webp">
            </label>
            <button type="submit">Régénérer cette scène</button>
          </form>
        </article>""")
    video = ""
    if (folder / "clipo-video.mp4").is_file():
        video = '<section class="final"><h2>Montage actuel</h2><video id="editor-video" controls preload="metadata" src="/video"></video></section>'
    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Éditeur Wealth Factory — {title}</title>
<style>

:root{{--bg:#080f1b;--surface:#0d1928;--panel:#111f30;--panel-2:#15263a;--line:#22364d;--line-soft:rgba(143,170,197,.12);--orange:#f28b3c;--orange-soft:rgba(242,139,60,.13);--text:#f4f7fb;--muted:#8fa3b8;--green:#57c99b;--red:#f07878;--blue:#77a9ff;--radius:18px}}
*{{box-sizing:border-box}}html{{scroll-behavior:smooth}}body{{margin:0;background:var(--bg);color:var(--text);font:14px/1.55 system-ui,-apple-system,'Segoe UI',sans-serif}}button,input,textarea,select{{font:inherit}}a{{color:inherit;text-decoration:none}}
.app-shell{{min-height:100vh;display:grid;grid-template-columns:244px minmax(0,1fr)}}
.sidebar{{position:sticky;top:0;height:100vh;padding:26px 16px 18px;background:#0a1421;border-right:1px solid var(--line-soft);display:flex;flex-direction:column;gap:28px}}
.brand{{display:flex;align-items:center;gap:11px;padding:0 10px}}.brand-mark{{width:38px;height:38px;border-radius:12px;background:linear-gradient(145deg,#ffad63,#e56b2c);display:grid;place-items:center;color:#182232;font:800 17px 'Space Grotesk';box-shadow:0 8px 24px rgba(242,139,60,.2)}}.brand-name{{font:700 19px system-ui,sans-serif;letter-spacing:.02em}}.brand-name span{{color:var(--orange)}}
.workspace-label{{padding:0 12px;color:#60768d;font-size:10px;font-weight:800;letter-spacing:.16em;text-transform:uppercase}}
.nav-list{{display:grid;gap:5px;margin-top:-18px}}.nav-link{{display:flex;align-items:center;gap:12px;padding:11px 12px;border-radius:11px;color:#9eb0c3;font-size:13px;font-weight:600;transition:.18s}}.nav-link:hover,.nav-link.active{{background:var(--orange-soft);color:#ffd0a7}}.nav-icon{{width:19px;text-align:center;font-size:15px;color:var(--orange)}}
.sidebar-spacer{{flex:1}}.plan-card{{padding:14px;border:1px solid var(--line);border-radius:14px;background:linear-gradient(145deg,#12253a,#0d1928)}}.plan-card strong{{display:block;font-size:12px}}.plan-card p{{margin:5px 0 0;color:var(--muted);font-size:11px;line-height:1.5}}.local-pill{{display:inline-flex;align-items:center;gap:6px;margin-top:12px;color:#9de3c4;font-size:10px;font-weight:800;letter-spacing:.08em;text-transform:uppercase}}.local-pill:before{{content:"";width:6px;height:6px;border-radius:50%;background:var(--green)}}
.workspace{{min-width:0}}.topbar{{height:68px;padding:0 clamp(18px,3vw,42px);display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid var(--line-soft);background:rgba(9,18,30,.8)}}.crumbs{{color:var(--muted);font-size:12px}}.crumbs strong{{color:#eaf0f6}}.top-actions{{display:flex;align-items:center;gap:10px}}.top-status{{display:inline-flex;align-items:center;gap:7px;border:1px solid rgba(242,139,60,.25);background:var(--orange-soft);padding:7px 10px;border-radius:99px;color:#ffc18f;font-size:10px;font-weight:800;letter-spacing:.08em}}.top-status:before{{content:"";width:6px;height:6px;background:var(--orange);border-radius:50%}}
main{{width:min(1540px,100%);margin:auto;padding:30px clamp(16px,3vw,42px) 48px}}
.hero{{position:relative;overflow:hidden;padding:clamp(22px,3vw,36px);border:1px solid #2a4057;border-radius:22px;background:radial-gradient(ellipse at 86% 20%,rgba(242,139,60,.18),transparent 34%),linear-gradient(120deg,#142a40,#101d2d 68%,#17283a);box-shadow:0 18px 60px rgba(0,0,0,.18)}}
.hero:after{{content:"";position:absolute;right:6%;top:-85px;width:280px;height:280px;border:1px solid rgba(242,139,60,.14);border-radius:50%;box-shadow:0 0 0 28px rgba(242,139,60,.025),0 0 0 58px rgba(242,139,60,.02);pointer-events:none}}
.eyebrow{{display:flex;align-items:center;gap:9px;color:#f5a66c;font-size:10px;font-weight:800;letter-spacing:.16em;text-transform:uppercase}}.eyebrow-dot{{width:7px;height:7px;border-radius:2px;background:var(--orange);transform:rotate(45deg)}}
.hero h1{{position:relative;z-index:1;margin:13px 0 7px;font:700 clamp(27px,4vw,42px)/1.12 system-ui,sans-serif;letter-spacing:-.04em;max-width:850px;overflow-wrap:anywhere}}.hero-copy{{position:relative;z-index:1;max-width:700px;color:#a9bbcd;font-size:14px;margin:0}}.hero-bottom{{position:relative;z-index:1;display:flex;align-items:center;justify-content:space-between;gap:14px;margin-top:24px;flex-wrap:wrap}}.hero-meta{{display:flex;gap:18px;flex-wrap:wrap;color:#a4b7ca;font-size:11px}}.hero-meta span{{display:flex;align-items:center;gap:7px}}.hero-meta b{{color:#f5f7fa;font-weight:700}}.hero-actions{{display:flex;gap:9px;flex-wrap:wrap}}.button-secondary{{display:inline-flex;align-items:center;justify-content:center;padding:9px 13px;border:1px solid #40556c;border-radius:10px;color:#e4edf6;background:rgba(8,16,27,.35);font-size:11px;font-weight:700}}.button-primary{{display:inline-flex;align-items:center;justify-content:center;padding:10px 15px;border:0;border-radius:10px;color:#1b2634;background:var(--orange);font-size:11px;font-weight:800}}
.metrics{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:13px;margin:17px 0 30px}}.metric{{padding:16px 17px;border:1px solid var(--line-soft);border-radius:15px;background:linear-gradient(145deg,#122236,#0e1a29)}}.metric-top{{display:flex;align-items:center;justify-content:space-between;color:var(--muted);font-size:11px;font-weight:600}}.metric-icon{{width:28px;height:28px;border-radius:9px;display:grid;place-items:center;background:var(--orange-soft);color:#ffb477;font-size:13px}}.metric-value{{margin-top:11px;font:700 25px system-ui,sans-serif;letter-spacing:-.04em}}.metric-note{{margin-top:2px;color:#71869d;font-size:10px}}.metric-value.qa-value{{font-size:18px;letter-spacing:0;color:#ffc18f}}
.section-heading{{display:flex;align-items:end;justify-content:space-between;gap:12px;margin:29px 0 14px}}.section-heading h2{{margin:0;font:700 19px system-ui,sans-serif;letter-spacing:-.025em}}.section-heading p{{margin:3px 0 0;color:var(--muted);font-size:11px}}.section-kicker{{color:#6e849a;font-size:10px;font-weight:800;letter-spacing:.13em;text-transform:uppercase}}
.timeline-history{{display:flex;gap:8px;align-items:center}}.timeline-history form{{margin:0}}.timeline-history button{{width:auto;padding:8px 12px;font-size:10px}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,330px),1fr));gap:15px}}
.scene,.final{{background:linear-gradient(160deg,#14263a,#0f1d2c);border:1px solid var(--line);border-radius:17px;padding:16px;min-width:0;box-shadow:0 8px 28px rgba(0,0,0,.1)}}.scene{{transition:border-color .18s,transform .18s,box-shadow .18s}}.scene:hover{{border-color:#49617a;transform:translateY(-2px);box-shadow:0 14px 34px rgba(0,0,0,.18)}}.scene[draggable="true"]{{cursor:grab}}.scene.dragging{{opacity:.45;border-color:var(--orange)}}.scene.drop-target{{outline:2px dashed var(--orange);outline-offset:3px}}
.scene-top{{display:flex;justify-content:space-between;align-items:center;gap:8px;color:var(--muted);font-size:11px;margin-bottom:9px}}.scene-top strong{{color:#f7b17b;font:700 12px system-ui,sans-serif}}.scene-top span{{padding:4px 8px;border-radius:99px;background:#1a3046;color:#9fb2c5;font-size:10px}}.timecode{{font-size:10px;color:#71879d;margin:0 0 9px;font-variant-numeric:tabular-nums}}.timeline-track{{height:4px;background:#091320;border-radius:99px;overflow:hidden;margin-bottom:11px}}.timeline-track span{{display:block;height:100%;background:linear-gradient(90deg,#e87531,#ffbd78);border-radius:99px}}
.timeline-controls{{display:flex;gap:6px;margin:0 0 11px}}.timeline-controls form{{flex:1}}.timeline-controls button{{padding:7px 5px;font-size:10px}}button:disabled{{opacity:.35;cursor:not-allowed}}.preview{{width:100%;height:220px;object-fit:contain;background:#080f19;border:1px solid rgba(143,170,197,.12);border-radius:12px}}.audio-track{{display:flex;align-items:center;gap:8px;justify-content:space-between;margin:10px 0;padding:9px 10px;border:1px solid var(--line-soft);border-radius:10px;background:#0b1725;font-size:10px;color:var(--muted)}}.audio-track audio{{width:min(100%,190px);height:30px}}.audio-track .sync-audio{{width:auto;padding:7px 9px;font-size:10px;white-space:nowrap}}.audio-track.unavailable{{opacity:.6}}
.mix-panel{{margin-top:20px;padding:clamp(17px,2.4vw,26px)}}.mix-grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:15px;margin-top:15px}}.mix-control{{padding:15px;border:1px solid var(--line-soft);border-radius:13px;background:#0b1725}}.mix-control label{{display:flex;justify-content:space-between;gap:12px;align-items:center;color:#e5edf6;font-size:12px}}.mix-control output{{color:#ffb477;font-variant-numeric:tabular-nums;font-weight:800}}.mix-control input[type=range]{{width:100%;accent-color:var(--orange);margin:14px 0 7px}}.mix-help{{color:var(--muted);font-size:10px}}.mix-actions{{display:flex;align-items:center;gap:12px;margin-top:14px;flex-wrap:wrap}}.mix-actions button{{max-width:260px}}.mix-warning{{color:#9db1c5;font-size:10px}}
.subtitle-track{{margin:10px 0;padding:11px;border:1px solid var(--line-soft);border-left:3px solid var(--orange);background:#0b1725;border-radius:10px;font-size:11px}}.subtitle-track strong{{font-size:9px;letter-spacing:.12em;color:#ffb477}}.subtitle-track p{{margin:6px 0;white-space:pre-wrap}}.caption-edit{{display:grid;grid-template-columns:1fr;gap:6px;margin:8px 0;padding-top:8px;border-top:1px solid var(--line-soft)}}.caption-edit textarea{{min-height:52px}}.caption-edit button{{padding:8px;font-size:10px}}.subtitle-track time{{color:#8095aa;font-variant-numeric:tabular-nums}}.subtitle-track.unavailable{{opacity:.6}}.narration{{min-height:48px;font-weight:600;color:#d9e3ed;font-size:12px;line-height:1.6}}
label{{display:block;color:#a4b5c7;font-size:11px;font-weight:600;margin:11px 0}}select,input[type=file],input[type=text]{{display:block;width:100%;margin-top:6px;background:#0a1624;color:var(--text);border:1px solid #2b4057;padding:10px;border-radius:9px}}textarea{{display:block;width:100%;margin-top:6px;background:#0a1624;color:var(--text);border:1px solid #2b4057;padding:10px;border-radius:9px;font:inherit}}button{{width:100%;border:0;border-radius:9px;padding:11px;background:var(--orange);color:#172334;font-weight:800;cursor:pointer;transition:filter .15s,transform .15s}}button:hover{{filter:brightness(1.08)}}button:active{{transform:translateY(1px)}}
.final{{margin-top:18px}}.final video{{width:100%;max-height:72vh;background:#05080d;border-radius:13px}}.video-shell{{padding:14px;background:#080f19;border:1px solid var(--line-soft);border-radius:14px}}.export{{margin-top:20px;padding:clamp(17px,2.4vw,26px)}}.export form{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,230px),1fr));gap:10px}}.export-intro{{max-width:760px;color:var(--muted);font-size:12px}}.export-note{{display:flex;align-items:center;gap:9px;margin-top:14px;padding:10px 12px;border-radius:10px;background:rgba(87,201,155,.08);border:1px solid rgba(87,201,155,.18);color:#a7dfc8;font-size:10px}}
.notice{{margin:0 0 14px}}.success,.error{{padding:12px 14px;border-radius:10px;font-size:12px}}.success{{background:rgba(87,201,155,.1);border:1px solid rgba(87,201,155,.25);color:#a8e4cb}}.error{{background:rgba(240,120,120,.1);border:1px solid rgba(240,120,120,.25);color:#ffc0c0}}
footer{{padding:20px 2px;color:#71869b;font-size:10px;line-height:1.6}}.empty-state{{padding:30px;border:1px dashed #30465d;border-radius:14px;color:var(--muted);text-align:center}}
@media(max-width:1050px){{.app-shell{{grid-template-columns:76px minmax(0,1fr)}}.sidebar{{padding:22px 10px}}.brand{{justify-content:center;padding:0}}.brand-name,.workspace-label,.nav-label,.plan-card{{display:none}}.nav-link{{justify-content:center;padding:12px 8px}}.nav-icon{{font-size:17px}}}}
@media(max-width:700px){{.app-shell{{display:block}}.sidebar{{position:static;height:auto;padding:10px 14px;border-right:0;border-bottom:1px solid var(--line-soft);flex-direction:row;align-items:center;justify-content:space-between}}.brand{{justify-content:flex-start}}.brand-name{{display:block;font-size:16px}}.nav-list{{display:flex;margin:0;gap:3px}}.nav-link{{padding:9px}}.nav-label,.workspace-label,.sidebar-spacer,.plan-card{{display:none}}.topbar{{height:50px;padding:0 16px}}main{{padding:17px 13px 30px}}.metrics{{grid-template-columns:repeat(2,minmax(0,1fr));gap:9px;margin:12px 0 24px}}.metric{{padding:12px}}.metric-value{{font-size:21px}}.hero{{padding:21px 18px;border-radius:17px}}.hero h1{{font-size:29px}}.hero-meta{{gap:10px}}.hero-bottom{{align-items:flex-start}}.hero-actions{{width:100%}}.hero-actions>*{{flex:1}}.grid{{grid-template-columns:1fr}}.section-heading{{align-items:flex-start;flex-direction:column}}.scene{{padding:13px}}.preview{{height:200px}}.audio-track{{flex-wrap:wrap}}.audio-track audio{{flex:1;min-width:120px}}}}
@media(max-width:390px){{.nav-link{{padding:8px}}.nav-icon{{font-size:14px}}.brand-mark{{width:33px;height:33px}}.hero h1{{font-size:25px}}}}
</style></head>
<body>
<div class="app-shell">
  <aside class="sidebar">
    <div class="brand"><div class="brand-mark">C</div><div class="brand-name">CLIPO<span>.</span></div></div>
    <div class="workspace-label">Espace de travail</div>
    <nav class="nav-list" aria-label="Navigation principale">
      <a class="nav-link active" href="#overview"><span class="nav-icon">⌂</span><span class="nav-label">Vue d'ensemble</span></a>
      <a class="nav-link" href="#timeline"><span class="nav-icon">▤</span><span class="nav-label">Montage & scènes</span></a>
      <a class="nav-link" href="#preview"><span class="nav-icon">▷</span><span class="nav-label">Lecteur vidéo</span></a>
      <a class="nav-link" href="#audio"><span class="nav-icon">♫</span><span class="nav-label">Mixage audio</span></a>
      <a class="nav-link" href="#exports"><span class="nav-icon">⇧</span><span class="nav-label">Exports</span></a>
    </nav>
    <div class="sidebar-spacer"></div>
    <div class="plan-card"><strong>CLIPO Studio</strong><p>Environnement de prévisualisation et de contrôle avant livraison.</p><span class="local-pill">Session locale</span></div>
  </aside>
  <div class="workspace">
    <div class="topbar"><div class="crumbs">CLIPO Studio&nbsp; / &nbsp;<strong>Projet vidéo</strong></div><div class="top-actions"><span class="top-status">REVUE HUMAINE REQUISE</span></div></div>
    <main>
      <div class="notice">{notice}</div>
      <section class="hero" id="overview">
        <div class="eyebrow"><span class="eyebrow-dot"></span> Studio de production · Wealth Factory</div>
        <h1>{title}</h1>
        <p class="hero-copy">Pilotez vos scènes, contrôlez la narration, ajustez les sous-titres et préparez vos livrables depuis un espace de production unifié.</p>
        <div class="hero-bottom">
          <div class="hero-meta"><span>◈ <b>{len(manifest)} scènes</b></span><span>◷ <b>{srt_timestamp(total_duration).replace(',', '.')}</b></span><span>◎ <b>7 destinations d'export</b></span></div>
          <div class="hero-actions"><a class="button-secondary" href="#timeline">Explorer les scènes ↓</a><a class="button-primary" href="#exports">Préparer la livraison ↗</a></div>
        </div>
      </section>
      <section class="metrics" aria-label="Indicateurs du projet">
        <article class="metric"><div class="metric-top"><span>Scènes au montage</span><span class="metric-icon">▤</span></div><div class="metric-value">{len(manifest):02d}</div><div class="metric-note">Séquences du projet</div></article>
        <article class="metric"><div class="metric-top"><span>Durée totale</span><span class="metric-icon">◷</span></div><div class="metric-value">{srt_timestamp(total_duration).replace(',', '.')}</div><div class="metric-note">Durée cumulée des scènes</div></article>
        <article class="metric"><div class="metric-top"><span>Destinations</span><span class="metric-icon">⇧</span></div><div class="metric-value">07</div><div class="metric-note">Packs de livraison disponibles</div></article>
        <article class="metric"><div class="metric-top"><span>Contrôle technique</span><span class="metric-icon">✓</span></div><div class="metric-value qa-value">À vérifier</div><div class="metric-note">Revue avant toute publication</div></article>
      </section>
      <section class="section-heading" id="timeline"><div><div class="section-kicker">Montage & postproduction</div><h2>Timeline · {len(manifest)} scènes · {srt_timestamp(total_duration).replace(',', '.')}</h2><p>Glissez les cartes pour réordonner les scènes. Les sous-titres sont recalés avant réassemblage et contrôle qualité.</p></div><div class="timeline-history"><form action="/undo" method="post" enctype="multipart/form-data"><button type="submit" {undo_disabled}>↶ Annuler</button></form><form action="/redo" method="post" enctype="multipart/form-data"><button type="submit" {redo_disabled}>↷ Rétablir</button></form></div></section>
      <div class="grid">{''.join(cards)}</div>
      {video}
      <section class="final mix-panel" id="audio">
        <div class="section-kicker">Postproduction · Mixage multipiste</div>
        <h2>Équilibrer la narration et la musique</h2>
        <p class="export-intro">Ajustez séparément le niveau de la voix et du fond musical. Le MP4 est ensuite réassemblé et soumis au contrôle qualité technique avant validation.</p>
        <form action="/audio" method="post" enctype="multipart/form-data">
          <div class="mix-grid">
            <div class="mix-control">
              <label for="music-gain">♫ Fond musical <output id="music-gain-value">{music_gain:.3f}</output></label>
              <input id="music-gain" name="music_gain" type="range" min="0" max="0.12" step="0.005" value="{music_gain:.3f}">
              <div class="mix-help">{'Piste active · work/original-music-bed.wav' if music_available else 'Aucune piste active : importez une musique ci-dessous.'}</div>
            </div>
            <div class="mix-control">
              <label for="voice-gain">◖ Narration <output id="voice-gain-value">{voice_gain:.2f}×</output></label>
              <input id="voice-gain" name="voice_gain" type="range" min="0.5" max="1.5" step="0.05" value="{voice_gain:.2f}">
              <div class="mix-help">Gain appliqué à la voix avant le traitement de dynamique et la normalisation finale.</div>
            </div>
            <div class="mix-control">
              <label for="music-file">Importer / remplacer la musique</label>
              <input id="music-file" name="music" type="file" accept=".wav,.mp3,.m4a,.aac,.ogg,.flac">
              <div class="mix-help">20 Mo maximum. Utilisez uniquement une piste dont vous détenez les droits d'utilisation.</div>
            </div>
          </div>
          <div class="mix-actions"><button type="submit">Appliquer le mixage et relancer la QA</button><span class="mix-warning">L'ancien MP4 est conservé si le contrôle qualité échoue.</span></div>
        </form>
      </section>
      <section class="final export" id="exports">
        <div class="section-kicker">Distribution · Préparation des livrables</div>
        <h2>Préparer les exports multiplateformes</h2>
        <p class="export-intro">Crée sept dossiers de livraison : YouTube Shorts, TikTok, Instagram Reels, Facebook Reels, Pinterest, Snapchat et LinkedIn. Chaque pack contient la vidéo, les sous-titres et ses métadonnées.</p>
        <form action="/export" method="post" enctype="multipart/form-data">
          <label>Titre
            <input name="title" maxlength="100" required value="{title}">
          </label>
          <label>Description / légende
            <textarea name="caption" rows="4" required placeholder="Résumé clair de la vidéo, avec sa promesse et son contexte."></textarea>
          </label>
          <label>Hashtags (séparés par des virgules)
            <input name="hashtags" placeholder="finance, budget, WealthFactory">
          </label>
          <label>Divulgation (facultative)
            <input name="disclosure" placeholder="Contenu réalisé avec l'aide de l'IA…">
          </label>
          <button type="submit">Générer les 7 packs de livraison</button>
        </form>
        <div class="export-note">✓ &nbsp; Rien n'est envoyé ni publié. Les fichiers restent à vérifier et à valider avant diffusion.</div>
      </section>
      <footer>CLIPO Studio · Interface de prévisualisation locale. Les scènes régénérées sont réassemblées et soumises à la QA technique. Une revue humaine du contenu, des droits, des sources et du rendu final reste obligatoire. Aucune publication n'est effectuée.</footer>
    </main>
  </div>
</div>
<script>
let draggedScene = null;
document.querySelectorAll(".scene[draggable='true']").forEach((card) => {{
  card.addEventListener("dragstart", (event) => {{
    if (event.target.closest("button, input, textarea, select, form, audio, video")) {{ event.preventDefault(); return; }}
    draggedScene = card;
    card.classList.add("dragging");
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", card.dataset.sceneId);
  }});
  card.addEventListener("dragover", (event) => {{
    if (!draggedScene || draggedScene === card) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = "move";
    card.classList.add("drop-target");
  }});
  card.addEventListener("dragleave", () => card.classList.remove("drop-target"));
  card.addEventListener("drop", async (event) => {{
    event.preventDefault();
    card.classList.remove("drop-target");
    if (!draggedScene || draggedScene === card) return;
    const rect = card.getBoundingClientRect();
    const placement = event.clientY < rect.top + rect.height / 2 ? "before" : "after";
    const data = new FormData();
    data.append("scene_id", draggedScene.dataset.sceneId);
    data.append("target_scene_id", card.dataset.sceneId);
    data.append("placement", placement);
    const response = await fetch("/reorder", {{ method: "POST", body: data }});
    const htmlText = await response.text();
    document.open(); document.write(htmlText); document.close();
  }});
  card.addEventListener("dragend", () => {{
    card.classList.remove("dragging");
    document.querySelectorAll(".scene.drop-target").forEach((item) => item.classList.remove("drop-target"));
    draggedScene = null;
  }});
}});
document.querySelectorAll("#music-gain, #voice-gain").forEach((slider) => {{
  slider.addEventListener("input", () => {{
    const output = document.getElementById(slider.id + "-value");
    if (output) output.textContent = slider.id === "voice-gain"
      ? Number(slider.value).toFixed(2) + "×"
      : Number(slider.value).toFixed(3);
  }});
}});
document.addEventListener("click", (event) => {{
  const syncButton = event.target.closest("[data-play-scene]");
  if (syncButton) {{
    const card = syncButton.closest(".scene");
    const audio = card && card.querySelector(".audio-track audio");
    const video = document.getElementById("editor-video");
    if (audio) {{ audio.currentTime = 0; audio.play().catch(() => {{}}); }}
    if (video) {{
      video.currentTime = Number(syncButton.dataset.playScene);
      video.play().catch(() => {{}});
      video.scrollIntoView({{ behavior: "smooth", block: "center" }});
    }}
    return;
  }}
  const button = event.target.closest("[data-seek]");
  if (!button) return;
  const video = document.getElementById("editor-video");
  if (!video) return;
  video.currentTime = Number(button.dataset.seek);
  video.play().catch(() => {{}});
  video.scrollIntoView({{ behavior: "smooth", block: "center" }});
}});
</script>
</body></html>"""


class SceneEditorHandler(BaseHTTPRequestHandler):
    episode_dir: Path

    def log_message(self, format: str, *args) -> None:
        return

    def send_body(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def send_page(self, status: int = 200, message: str = "", error: bool = False) -> None:
        try:
            page = render_page(self.episode_dir, message, error)
            self.send_body(status, page.encode("utf-8"), "text/html; charset=utf-8")
        except Exception as exc:
            body = f"Épisode non disponible : {html.escape(str(exc))}".encode("utf-8")
            self.send_body(500, body, "text/plain; charset=utf-8")

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self.send_page()
            return
        try:
            if parsed.path == "/asset":
                relative = parse_qs(parsed.query).get("path", [""])[0]
                if Path(relative).suffix.lower() not in ALLOWED_UPLOADS | ALLOWED_AUDIO_PREVIEWS | {".mp4", ".webm", ".ogv"}:
                    raise ValueError("Unsupported preview asset type.")
                asset = safe_asset(self.episode_dir, relative)
            elif parsed.path == "/video":
                asset = safe_asset(self.episode_dir, "clipo-video.mp4")
            elif parsed.path == "/export.zip":
                asset = safe_asset(self.episode_dir, "platform-exports.zip")
                self.send_body(200, asset.read_bytes(), "application/zip")
                return
            else:
                self.send_body(404, b"Not found", "text/plain; charset=utf-8")
                return
            mime = mimetypes.guess_type(asset.name)[0] or "application/octet-stream"
            self.send_body(200, asset.read_bytes(), mime)
        except Exception:
            self.send_body(404, b"Asset not found", "text/plain; charset=utf-8")

    def do_POST(self) -> None:
        route = urlparse(self.path).path
        if route not in {"/regenerate", "/export", "/reorder", "/subtitles", "/audio", "/undo", "/redo"}:
            self.send_body(404, b"Not found", "text/plain; charset=utf-8")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_UPLOAD_BYTES:
                raise ValueError("Invalid request size.")
            fields, upload = parse_multipart(self.headers.get("Content-Type", ""), self.rfile.read(length))
            if route in {"/undo", "/redo"}:
                metadata, manifest = load_episode(self.episode_dir)
                metadata_path = self.episode_dir / "metadata.json"
                subtitles_path = safe_asset(self.episode_dir, "subtitles.srt")
                ass_path = safe_asset(self.episode_dir, "subtitles.ass")
                output = self.episode_dir / "clipo-video.mp4"
                backup_video = self.episode_dir / "clipo-video.history-backup.mp4"
                old_metadata = metadata_path.read_text(encoding="utf-8")
                old_srt = subtitles_path.read_text(encoding="utf-8")
                old_ass = ass_path.read_text(encoding="utf-8")
                had_video = output.is_file()
                backup_video.unlink(missing_ok=True)
                if had_video:
                    shutil.copy2(output, backup_video)
                current = {"scene_manifest": manifest, "subtitles_srt": old_srt}
                target, updated_history = transition(load_history(self.episode_dir), route[1:], current)
                metadata["scene_manifest"] = target["scene_manifest"]
                updated_ass = ass_from_srt(target["subtitles_srt"])
                try:
                    metadata_tmp = metadata_path.with_suffix(".json.tmp")
                    srt_tmp = subtitles_path.with_suffix(".srt.tmp")
                    ass_tmp = ass_path.with_suffix(".ass.tmp")
                    metadata_tmp.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
                    srt_tmp.write_text(target["subtitles_srt"], encoding="utf-8")
                    ass_tmp.write_text(updated_ass, encoding="utf-8")
                    metadata_tmp.replace(metadata_path)
                    srt_tmp.replace(subtitles_path)
                    ass_tmp.replace(ass_path)
                    output = reassemble(self.episode_dir, target["scene_manifest"])
                    report = self.episode_dir / "verification-report.json"
                    env = os.environ.copy()
                    env.update({
                        "CLIPO_QA_VIDEO": str(output), "CLIPO_QA_SRT": str(subtitles_path),
                        "CLIPO_QA_META": str(metadata_path), "CLIPO_QA_REPORT": str(report),
                        "CLIPO_QA_PROFILE": str(PROJECT_ROOT / "quality" / "wealth-factory-reference.json"),
                    })
                    qa = subprocess.run([sys.executable, str(PROJECT_ROOT / "scripts" / "verify_video.py")], cwd=PROJECT_ROOT, env=env, check=False)
                    result = json.loads(report.read_text(encoding="utf-8")) if report.is_file() else {}
                    if qa.returncode != 0 or result.get("status") != "PASS":
                        raise RuntimeError(f"Historique restauré mais QA bloquante : {result.get('status', 'INVALID')}.")
                    save_history(self.episode_dir, updated_history)
                except Exception:
                    metadata_path.write_text(old_metadata, encoding="utf-8")
                    subtitles_path.write_text(old_srt, encoding="utf-8")
                    ass_path.write_text(old_ass, encoding="utf-8")
                    if had_video and backup_video.is_file():
                        backup_video.replace(output)
                    elif not had_video:
                        output.unlink(missing_ok=True)
                    raise
                finally:
                    backup_video.unlink(missing_ok=True)
                self.send_page(200, f"Timeline : action {route[1:]} appliquée, sous-titres recalés, montage réassemblé et QA PASS.")
                return
            if route == "/audio":
                metadata, manifest = load_episode(self.episode_dir)
                music_gain, voice_gain = validate_audio_mix(
                    float(fields.get("music_gain", "0.055")),
                    float(fields.get("voice_gain", "1.0")),
                )
                metadata_path = self.episode_dir / "metadata.json"
                output = self.episode_dir / "clipo-video.mp4"
                video_backup = self.episode_dir / "clipo-video.audio-mix-backup.mp4"
                had_video = output.is_file()
                video_backup.unlink(missing_ok=True)
                if had_video:
                    shutil.copy2(output, video_backup)
                work_dir = self.episode_dir / "work"
                work_dir.mkdir(exist_ok=True)
                music_path = work_dir / "original-music-bed.wav"
                music_backup = work_dir / "original-music-bed.backup.wav"
                staged_music = work_dir / "original-music-bed.staged.wav"
                had_music = music_path.is_file()
                music_backup.unlink(missing_ok=True)
                if had_music:
                    shutil.copy2(music_path, music_backup)
                upload_source = None
                if upload:
                    filename, payload = upload
                    suffix = Path(filename).suffix.lower()
                    if suffix not in ALLOWED_AUDIO_PREVIEWS:
                        raise ValueError("Import audio refusé : choisissez WAV, MP3, M4A, AAC, OGG ou FLAC.")
                    upload_dir = self.episode_dir / ".editor_uploads"
                    upload_dir.mkdir(exist_ok=True)
                    upload_source = upload_dir / ("music-source" + suffix)
                    upload_source.write_bytes(payload)
                    staged_music.unlink(missing_ok=True)
                    subprocess.run(
                        ["ffmpeg", "-y", "-i", str(upload_source), "-vn", "-ac", "2",
                         "-ar", "48000", "-c:a", "pcm_s16le", str(staged_music)],
                        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                    )
                    if not staged_music.is_file() or staged_music.stat().st_size <= 44:
                        raise ValueError("La piste audio importée est vide ou illisible.")
                old_metadata = metadata_path.read_text(encoding="utf-8")
                mix_settings = metadata.get("audio_mix", {})
                if not isinstance(mix_settings, dict):
                    mix_settings = {}
                mix_settings.update({"music_gain": music_gain, "voice_gain": voice_gain})
                if upload:
                    staged_music.replace(music_path)
                    mix_settings["music_track"] = "work/original-music-bed.wav"
                metadata["audio_mix"] = mix_settings
                temporary_metadata = metadata_path.with_suffix(".json.tmp")
                temporary_metadata.write_text(
                    json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
                )
                temporary_metadata.replace(metadata_path)
                try:
                    output = reassemble(self.episode_dir, manifest, music_gain, voice_gain)
                    report = self.episode_dir / "verification-report.json"
                    env = os.environ.copy()
                    env.update({
                        "CLIPO_QA_VIDEO": str(output),
                        "CLIPO_QA_SRT": str(self.episode_dir / "subtitles.srt"),
                        "CLIPO_QA_META": str(metadata_path),
                        "CLIPO_QA_REPORT": str(report),
                        "CLIPO_QA_PROFILE": str(PROJECT_ROOT / "quality" / "wealth-factory-reference.json"),
                    })
                    qa = subprocess.run(
                        [sys.executable, str(PROJECT_ROOT / "scripts" / "verify_video.py")],
                        cwd=PROJECT_ROOT, env=env, check=False,
                    )
                    result = json.loads(report.read_text(encoding="utf-8")) if report.is_file() else {}
                    if qa.returncode != 0 or result.get("status") != "PASS":
                        raise RuntimeError(
                            f"Mixage réassemblé mais QA bloquante : {result.get('status', 'INVALID')}."
                        )
                except Exception:
                    metadata_path.write_text(old_metadata, encoding="utf-8")
                    if upload:
                        if had_music and music_backup.is_file():
                            music_backup.replace(music_path)
                        else:
                            music_path.unlink(missing_ok=True)
                    if had_video and video_backup.is_file():
                        video_backup.replace(output)
                    elif not had_video:
                        output.unlink(missing_ok=True)
                    raise
                finally:
                    video_backup.unlink(missing_ok=True)
                    music_backup.unlink(missing_ok=True)
                    staged_music.unlink(missing_ok=True)
                    if upload_source:
                        upload_source.unlink(missing_ok=True)
                self.send_page(
                    200,
                    "Mixage audio appliqué" + (" et piste musicale remplacée" if upload else "")
                    + ", MP4 réassemblé et QA PASS. Revue humaine toujours requise.",
                )
                return
            if route == "/subtitles":
                metadata, manifest = load_episode(self.episode_dir)
                cue_number = int(fields.get("cue_number", "0"))
                subtitles_path = safe_asset(self.episode_dir, "subtitles.srt")
                ass_path = safe_asset(self.episode_dir, "subtitles.ass")
                old_srt = subtitles_path.read_text(encoding="utf-8")
                old_ass = ass_path.read_text(encoding="utf-8")
                updated_srt = edit_subtitle_caption(old_srt, cue_number, fields.get("caption", ""))
                updated_ass = ass_from_srt(updated_srt)
                temporary_srt = subtitles_path.with_suffix(".srt.tmp")
                temporary_ass = ass_path.with_suffix(".ass.tmp")
                temporary_srt.write_text(updated_srt, encoding="utf-8")
                temporary_ass.write_text(updated_ass, encoding="utf-8")
                temporary_srt.replace(subtitles_path)
                temporary_ass.replace(ass_path)
                output = reassemble(self.episode_dir, manifest)
                report = self.episode_dir / "verification-report.json"
                env = os.environ.copy()
                env.update({
                    "CLIPO_QA_VIDEO": str(output), "CLIPO_QA_SRT": str(subtitles_path),
                    "CLIPO_QA_META": str(self.episode_dir / "metadata.json"),
                    "CLIPO_QA_REPORT": str(report),
                    "CLIPO_QA_PROFILE": str(PROJECT_ROOT / "quality" / "wealth-factory-reference.json"),
                })
                qa = subprocess.run([sys.executable, str(PROJECT_ROOT / "scripts" / "verify_video.py")],
                                    cwd=PROJECT_ROOT, env=env, check=False)
                result = json.loads(report.read_text(encoding="utf-8")) if report.is_file() else {}
                if qa.returncode != 0 or result.get("status") != "PASS":
                    subtitles_path.write_text(old_srt, encoding="utf-8")
                    ass_path.write_text(old_ass, encoding="utf-8")
                    raise RuntimeError(f"Sous-titre modifié mais QA bloquante : {result.get('status', 'INVALID')}. Les fichiers de sous-titres ont été restaurés.")
                self.send_page(200, "Sous-titre enregistré, sous-titres incrustés régénérés et QA PASS. Revue humaine toujours requise.")
                return
            if route == "/reorder":
                metadata, manifest = load_episode(self.episode_dir)
                previous_srt = safe_asset(self.episode_dir, "subtitles.srt").read_text(encoding="utf-8")
                previous_snapshot = {"scene_manifest": manifest, "subtitles_srt": previous_srt}
                if fields.get("target_scene_id"):
                    updated = move_scene_before(manifest, fields.get("scene_id", ""),
                                                fields.get("target_scene_id", ""), fields.get("placement", "before"))
                else:
                    updated = reorder_manifest(manifest, fields.get("scene_id", ""), fields.get("direction", ""))
                subtitles_path = safe_asset(self.episode_dir, "subtitles.srt")
                remapped_srt = reorder_srt(subtitles_path.read_text(encoding="utf-8"), manifest, updated)
                temporary_srt = subtitles_path.with_suffix(".srt.tmp")
                temporary_srt.write_text(remapped_srt, encoding="utf-8")
                temporary_srt.replace(subtitles_path)
                metadata["scene_manifest"] = updated
                metadata_path = self.episode_dir / "metadata.json"
                temporary_metadata = metadata_path.with_suffix(".json.tmp")
                temporary_metadata.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
                temporary_metadata.replace(metadata_path)
                output = reassemble(self.episode_dir, updated)
                report = self.episode_dir / "verification-report.json"
                root = PROJECT_ROOT
                env = os.environ.copy()
                env.update({
                    "CLIPO_QA_VIDEO": str(output), "CLIPO_QA_SRT": str(subtitles_path),
                    "CLIPO_QA_META": str(metadata_path), "CLIPO_QA_REPORT": str(report),
                    "CLIPO_QA_PROFILE": str(root / "quality" / "wealth-factory-reference.json"),
                })
                qa = subprocess.run([sys.executable, str(root / "scripts" / "verify_video.py")],
                                    cwd=root, env=env, check=False)
                result = json.loads(report.read_text(encoding="utf-8")) if report.is_file() else {}
                if qa.returncode != 0 or result.get("status") != "PASS":
                    raise RuntimeError(f"Timeline réassemblée mais QA bloquante : {result.get('status', 'INVALID')}.")
                save_history(self.episode_dir, record_change(load_history(self.episode_dir), previous_snapshot))
                self.send_page(200, f"Timeline mise à jour. Annulation/rétablissement disponibles. Sous-titres recalés, montage réassemblé et QA PASS. Revue humaine toujours requise.")
                return
            if route == "/export":
                metadata, _ = load_episode(self.episode_dir)
                video = safe_asset(self.episode_dir, "clipo-video.mp4")
                subtitles = safe_asset(self.episode_dir, "subtitles.srt")
                title = fields.get("title", "").strip()
                caption = fields.get("caption", "").strip()
                hashtags = [tag.strip() for tag in fields.get("hashtags", "").split(",") if tag.strip()]
                disclosure = fields.get("disclosure", "").strip()
                output = self.episode_dir.parent / f"{self.episode_dir.name}-platform-exports"
                build_package(video, subtitles, output, title, caption, hashtags, disclosure)
                archive = self.episode_dir / "platform-exports.zip"
                temporary = archive.with_suffix(".zip.tmp")
                with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as bundle:
                    for item in sorted(output.rglob("*")):
                        if item.is_file() and not item.is_symlink():
                            bundle.write(item, item.relative_to(output.parent))
                temporary.replace(archive)
                self.send_page(200, "Les sept packs sont prêts. Téléchargement : /export.zip — rien n'a été publié.")
                return
            scene_id = fields.get("scene_id", "")
            mode = fields.get("mode", "")
            _, manifest = load_episode(self.episode_dir)
            if scene_id not in {item.get("scene_id") for item in manifest}:
                raise ValueError("Unknown scene ID.")
            if mode == "semantic":
                output = regenerate(self.episode_dir, scene_id, semantic=True)
            elif mode == "visual":
                if not upload or not upload[1]:
                    raise ValueError("Choose a PNG, JPG or WebP replacement image.")
                filename, data = upload
                suffix = Path(filename).suffix.lower()
                if suffix not in ALLOWED_UPLOADS:
                    raise ValueError("Only PNG, JPG and WebP images are accepted.")
                upload_dir = self.episode_dir / ".editor_uploads"
                upload_dir.mkdir(exist_ok=True)
                temporary = upload_dir / f"{scene_id}{suffix}"
                temporary.write_bytes(data)
                try:
                    output = regenerate(self.episode_dir, scene_id, temporary, semantic=False)
                finally:
                    temporary.unlink(missing_ok=True)
            else:
                raise ValueError("Choose a valid regeneration mode.")
            self.send_page(200, f"{scene_id} régénérée. Vidéo réassemblée : {output.name}. QA PASS ; revue humaine toujours requise.")
        except Exception as exc:
            self.send_page(422, str(exc), error=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", required=True, type=Path, help="Episode folder containing metadata.json")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    folder = args.work_dir.resolve()
    load_episode(folder)
    SceneEditorHandler.episode_dir = folder
    server = HTTPServer(("127.0.0.1", args.port), SceneEditorHandler)
    print(f"Éditeur local prêt : http://127.0.0.1:{args.port}")
    print("Accessible uniquement depuis cet ordinateur. Ctrl+C pour arrêter.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
