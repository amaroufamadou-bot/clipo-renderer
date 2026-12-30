#!/usr/bin/env python3
"""Loopback-only browser UI for reviewing and regenerating Wealth Factory scenes."""
from __future__ import annotations

import argparse
import html
import json
import mimetypes
import os
import re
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

from scripts.regenerate_scene import regenerate, reassemble, safe_asset, validate_episode_assets
from scripts.platform_export import build_package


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
            if name != "visual":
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
    for block in re.split(r"\n\s*\n", raw.strip()):
        lines = block.splitlines()
        if len(lines) < 3:
            raise ValueError("Invalid SRT block; subtitle preview unavailable.")
        match = pattern.match(lines[1].strip())
        if not match:
            raise ValueError("Invalid SRT timestamp; subtitle preview unavailable.")
        start, end = map(seconds, match.groups())
        owners = [item for item in bounds if item[0] - 0.02 <= start < item[1] + 0.02]
        if len(owners) != 1 or end > owners[0][1] + 0.08:
            raise ValueError("Subtitle crosses a scene boundary; subtitle preview unavailable.")
        grouped[owners[0][2]].append((f"{srt_timestamp(start)} → {srt_timestamp(end)}", "\n".join(lines[2:])))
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
    title = html.escape(str(metadata.get("title", "Wealth Factory episode")))
    notice = ""
    if message:
        cls = "error" if error else "success"
        notice = f'<p class="{cls}">{html.escape(message)}</p>'
    cards = []
    subtitle_tracks = subtitles_by_scene(safe_asset(folder, "subtitles.srt").read_text(encoding="utf-8"), manifest)
    total_duration = sum(float(scene.get("duration_seconds", 0)) for scene in manifest)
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
                f'<form class="caption-edit" action="/subtitles" method="post" enctype="multipart/form-data"><input type="hidden" name="cue_number" value="{cue_number}"><time>{html.escape(stamp)}</time><textarea name="caption" rows="2" maxlength="180" required>{html.escape(text)}</textarea><button type="submit">Enregistrer le sous-titre</button></form>' for cue_number, (stamp, text) in enumerate(caption_items, 1)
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
:root{{color-scheme:dark;--bg:#0b1724;--panel:#14283a;--line:#29465d;--orange:#f58b34;--text:#f4f1e9;--muted:#a9bac8}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 system-ui,sans-serif}}
header{{padding:24px clamp(16px,4vw,48px);border-bottom:1px solid var(--line);background:#102235}}
h1{{margin:0 0 6px;font-size:clamp(22px,3vw,32px)}}h2{{margin:0 0 14px}}p{{margin:8px 0}}
.sub{{color:var(--muted)}}main{{padding:24px clamp(12px,3vw,36px) 48px;max-width:1500px;margin:auto}}
.notice{{margin-bottom:20px}}.success,.error{{padding:12px 14px;border-radius:10px}}.success{{background:#163d34}}.error{{background:#512a2a}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:16px}}
.scene,.final{{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:14px;min-width:0}}
.scene[draggable="true"]{{cursor:grab}}.scene.dragging{{opacity:.45;border-color:var(--orange)}}.scene.drop-target{{outline:2px dashed var(--orange);outline-offset:3px}}.scene-top{{display:flex;justify-content:space-between;gap:8px;color:var(--muted);font-size:13px;margin-bottom:10px}}
.scene-top strong{{color:var(--orange)}}.timecode{{font-size:12px;color:var(--muted);margin:-4px 0 8px}}.timeline-track{{height:5px;background:#08121c;border-radius:99px;overflow:hidden;margin-bottom:10px}}.timeline-track span{{display:block;height:100%;background:var(--orange)}}.timeline-controls{{display:flex;gap:8px;margin:0 0 10px}}.timeline-controls form{{flex:1}}.timeline-controls button{{padding:8px}}button:disabled{{opacity:.35;cursor:not-allowed}}.preview{{width:100%;height:230px;object-fit:contain;background:#08121c;border-radius:8px}}
.audio-track{{display:flex;align-items:center;gap:10px;justify-content:space-between;margin:10px 0;padding:9px 10px;border:1px solid var(--line);border-radius:8px;background:#0b1724;font-size:11px;letter-spacing:.06em;color:var(--muted)}}.audio-track audio{{width:min(100%,230px);height:34px}}.audio-track .sync-audio{{width:auto;padding:8px 10px;font-size:11px;white-space:nowrap}}.audio-track.unavailable{{opacity:.6}}.subtitle-track{{margin:10px 0;padding:10px;border-left:3px solid var(--orange);background:#0b1724;border-radius:6px;font-size:12px}}.subtitle-track strong{{font-size:10px;letter-spacing:.08em;color:var(--orange)}}.subtitle-track p{{margin:6px 0;white-space:pre-wrap}}.caption-edit{{display:grid;grid-template-columns:1fr;gap:6px;margin:8px 0;padding-top:8px;border-top:1px solid var(--line)}}.caption-edit textarea{{min-height:54px}}.caption-edit button{{padding:8px;font-size:12px}}.subtitle-track time{{color:var(--muted);font-variant-numeric:tabular-nums}}.subtitle-track.unavailable{{opacity:.6}}.narration{{min-height:54px;font-weight:600}}label{{display:block;color:var(--muted);font-size:13px;margin:12px 0}}
select,input[type=file]{{display:block;width:100%;margin-top:6px;background:#0b1724;color:var(--text);border:1px solid var(--line);padding:10px;border-radius:8px}}
button{{width:100%;border:0;border-radius:8px;padding:12px;background:var(--orange);color:#182332;font-weight:800;cursor:pointer}}
.final{{margin-top:24px}}.final video{{width:100%;max-height:70vh;background:#000}}
.export form{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:10px}}
textarea{{display:block;width:100%;margin-top:6px;background:#0b1724;color:var(--text);border:1px solid var(--line);padding:10px;border-radius:8px;font:inherit}}
footer{{padding:18px;color:var(--muted);font-size:12px}}
@media(max-width:500px){{.scene{{padding:10px}}.preview{{height:190px}}}}
</style></head>
<body><header><h1>Wealth Factory — Éditeur de scènes</h1><div class="sub">{title} · {len(manifest)} scènes · Interface locale uniquement</div></header>
<main><div class="notice">{notice}</div><section class="final"><h2>Timeline · {len(manifest)} scènes · {srt_timestamp(total_duration).replace(',', '.')}</h2><p class="sub">Clique sur « Voir dans le montage » pour accéder au début d'une scène. Réorganise les scènes avec les flèches ; les sous-titres sont recalés avant réassemblage et QA.</p></section><div class="grid">{''.join(cards)}</div>{video}

<section class="final export">
  <h2>Préparer les exports multiplateformes</h2>
  <p class="sub">Crée sept dossiers de livraison : YouTube Shorts, TikTok, Instagram Reels, Facebook Reels, Pinterest, Snapchat et LinkedIn. Rien n'est envoyé ni publié.</p>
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
</section>
</main>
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
<footer>Les scènes régénérées sont réassemblées et soumises à la QA technique. Une revue humaine du contenu, des droits et du rendu final reste obligatoire. Aucune publication n'est effectuée.</footer>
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
        if route not in {"/regenerate", "/export", "/reorder", "/subtitles"}:
            self.send_body(404, b"Not found", "text/plain; charset=utf-8")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_UPLOAD_BYTES:
                raise ValueError("Invalid request size.")
            fields, upload = parse_multipart(self.headers.get("Content-Type", ""), self.rfile.read(length))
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
                self.send_page(200, f"Timeline mise à jour. Sous-titres recalés, montage réassemblé et QA PASS. Revue humaine toujours requise.")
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
                self.send_page(200, "Les trois packs sont prêts. Téléchargement : /export.zip — rien n'a été publié.")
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
