#!/usr/bin/env python3
"""Brand-neutral Clipo long-form renderer (3–10 min, 16:9)."""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageEnhance

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from render import synthesize, count_narration_words, font_path, fetch_licensed_photo, PHOTO_CACHE, PHOTO_USED  # noqa: E402

WIDTH, HEIGHT, FPS = 1920, 1080, 30
MIN_WORDS, MAX_WORDS = 450, 1500
MIN_SECONDS, MAX_SECONDS = 180.0, 600.0


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", text.strip())) if s.strip()]


def parse_chapters(raw: str) -> list[dict]:
    """Parse Markdown H1/H2 chapters; without headings, create balanced chapters."""
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("A non-empty narration script is required.")
    chapters: list[dict] = []
    current_title = "Introduction"
    current: list[str] = []
    for line in raw.splitlines():
        match = re.match(r"^\s{0,3}#{1,2}\s+(.+?)\s*$", line)
        if match:
            if current:
                chapters.append({"title": current_title, "text": " ".join(current)})
            current_title = match.group(1).strip()[:90]
            current = []
        elif line.strip() and not line.lstrip().startswith("#"):
            current.append(line.strip())
    if current:
        chapters.append({"title": current_title, "text": " ".join(current)})
    if len(chapters) <= 1:
        source_text = " ".join(ch["text"] for ch in chapters) if chapters else raw
        all_sentences = sentences(source_text)
        chapters = []
        bucket: list[str] = []
        count = 0
        for sentence in all_sentences:
            n = count_narration_words(sentence)
            if bucket and count >= 105 and count + n > 145:
                chapters.append({"title": f"Chapitre {len(chapters) + 1}", "text": " ".join(bucket)})
                bucket, count = [], 0
            bucket.append(sentence)
            count += n
        if bucket:
            chapters.append({"title": f"Chapitre {len(chapters) + 1}", "text": " ".join(bucket)})
    # Split oversized chapters while preserving sentence boundaries.
    balanced: list[dict] = []
    for chapter in chapters:
        bucket: list[str] = []
        count = 0
        for sentence in sentences(chapter["text"]):
            n = count_narration_words(sentence)
            if bucket and count >= 115 and count + n > 155:
                balanced.append({"title": chapter["title"] if not balanced or balanced[-1]["title"] != chapter["title"] else chapter["title"] + " (suite)", "text": " ".join(bucket)})
                bucket, count = [], 0
            bucket.append(sentence)
            count += n
        if bucket:
            balanced.append({"title": chapter["title"] if not balanced or balanced[-1]["title"] != chapter["title"] else chapter["title"] + " (suite)", "text": " ".join(bucket)})
    if len(balanced) < 3:
        raise ValueError("Long-form needs at least 3 editorial chapters; add chapter headings or more narration.")
    total = sum(count_narration_words(ch["text"]) for ch in balanced)
    if not MIN_WORDS <= total <= MAX_WORDS:
        raise ValueError(f"Long-form script must contain {MIN_WORDS}–{MAX_WORDS} spoken words (received {total}).")
    return balanced


def narration_chunks(chapter_text: str, min_words: int = 10, max_words: int = 20) -> list[str]:
    result: list[str] = []
    current: list[str] = []
    count = 0
    for sentence in sentences(chapter_text):
        n = count_narration_words(sentence)
        if current and count + n > max_words and count >= min_words:
            result.append(" ".join(current))
            current, count = [], 0
        current.append(sentence)
        count += n
    if current:
        result.append(" ".join(current))
    if len(result) > 1 and count_narration_words(result[-1]) < 15:
        result[-2] += " " + result[-1]
        result.pop()
    return result


def stamp(seconds: float) -> str:
    ms = max(0, round(seconds * 1000))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, milli = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{milli:03d}"


def draw_card(path: Path, title: str, chapter: str, text: str, index: int, total: int,
              visual_style: str = "editorial", photo_path: Path | None = None,
              brand_name: str = "CLIPO", photo_credit: str = "") -> None:
    themes = {
        "editorial": ("#0d1626", "#1f2d3e", (64, 190, 176, 255), (235, 190, 110, 255), (247, 249, 252, 255), (220, 228, 238, 255)),
        "illustration": ("#101a32", "#293f66", (118, 183, 255, 255), (255, 184, 116, 255), (250, 251, 255, 255), (224, 233, 249, 255)),
        "archive": ("#211b14", "#514333", (196, 151, 91, 255), (231, 205, 157, 255), (249, 239, 218, 255), (231, 218, 190, 255)),
        "storytelling": ("#1a1428", "#3b2856", (190, 132, 255, 255), (255, 169, 123, 255), (250, 244, 255, 255), (232, 220, 247, 255)),
        "minimal": ("#e9ece9", "#f7f8f6", (35, 122, 112, 255), (190, 119, 60, 255), (32, 43, 47, 255), (64, 75, 79, 255)),
    }
    if visual_style not in themes:
        raise ValueError("Unsupported long-form visual style: " + visual_style)
    black, white, accent, highlight, foreground, body = themes[visual_style]
    if photo_path and photo_path.is_file():
        photo = ImageOps.fit(Image.open(photo_path).convert("RGB"), (WIDTH, HEIGHT),
                             method=Image.Resampling.LANCZOS, centering=(0.5, 0.45))
        photo = ImageEnhance.Color(photo).enhance(1.08)
        photo = ImageEnhance.Contrast(photo).enhance(1.12)
        image = Image.blend(photo, Image.new("RGB", (WIDTH, HEIGHT), black), 0.48)
    else:
        gradient = Image.linear_gradient("L").resize((WIDTH, HEIGHT))
        image = ImageOps.colorize(gradient, black=black, white=white).convert("RGB")
    draw = ImageDraw.Draw(image, "RGBA")
    outline = (*accent[:3], 70)
    draw.rounded_rectangle((110, 100, WIDTH - 110, HEIGHT - 100), radius=42, outline=outline, width=3)
    draw.rounded_rectangle((150, 150, 166, HEIGHT - 150), radius=8, fill=accent)
    draw.ellipse((WIDTH - 620, 150, WIDTH - 180, 590), outline=(*accent[:3], 55), width=8)
    draw.ellipse((WIDTH - 520, 250, WIDTH - 280, 490), outline=(*highlight[:3], 70), width=5)
    regular = ImageFont.truetype(str(font_path(False)), 42)
    bold = ImageFont.truetype(str(font_path(True)), 66)
    small = ImageFont.truetype(str(font_path(True)), 28)
    draw.text((220, 205), brand_name[:24].upper() + "  /  LONG-FORM", font=small, fill=accent)
    draw.text((220, 275), title[:70], font=bold, fill=foreground)
    if photo_path and photo_path.is_file():
        draw.rounded_rectangle((WIDTH - 620, HEIGHT - 178, WIDTH - 150, HEIGHT - 118), radius=18, fill=(5, 12, 22, 185))
        credit_font = ImageFont.truetype(str(font_path(True)), 18)
        credit = textwrap.shorten(photo_credit or "Wikimedia Commons — licence details in credits.txt", width=150, placeholder="…")
        draw.text((220, HEIGHT - 278), "SOURCE : " + credit, font=credit_font, fill=body)
    draw.text((220, 395), chapter[:90], font=small, fill=highlight)
    excerpt = textwrap.wrap(text, width=52)[:5]
    y = 500
    for line in excerpt:
        draw.text((220, y), line, font=regular, fill=body)
        y += 62
    draw.rounded_rectangle((220, HEIGHT - 220, WIDTH - 220, HEIGHT - 212), radius=4, fill=(*foreground[:3], 55))
    progress = int((index / max(total, 1)) * (WIDTH - 440))
    draw.rounded_rectangle((220, HEIGHT - 220, 220 + progress, HEIGHT - 212), radius=4, fill=accent)
    draw.text((220, HEIGHT - 185), f"{index:02d} / {total:02d}", font=small, fill=body)
    image.save(path, quality=94)


def probe(path: Path) -> dict:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,codec_name,width,height",
         "-of", "json", str(path)], text=True, capture_output=True, check=True
    )
    data = json.loads(result.stdout)
    video = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    audio = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not video or not audio:
        raise RuntimeError("MP4 must contain video and audio streams.")
    return {"duration_seconds": float(data["format"]["duration"]), "width": int(video["width"]),
            "height": int(video["height"]), "video_codec": video["codec_name"], "audio_codec": audio["codec_name"]}


def write_vtt(srt_path: Path, output_path: Path) -> int:
    raw = srt_path.read_text(encoding="utf-8-sig").strip()
    blocks = re.split(r"\n\s*\n", raw) if raw else []
    cues = []
    for block in blocks:
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        timing = next((line for line in lines if "-->" in line), None)
        if not timing:
            continue
        cues.append("\n".join([timing.replace(",", "."), *[line for line in lines if line != timing and not line.isdigit()]]))
    output_path.write_text("WEBVTT\n\n" + "\n\n".join(cues) + "\n", encoding="utf-8")
    return len(cues)


def write_chapters(chapters: list[dict], output_path: Path) -> None:
    def clock(seconds: float) -> str:
        value = max(0, int(seconds))
        hours, remainder = divmod(value, 3600)
        minutes, seconds_part = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds_part:02d}"
    lines = [f"{clock(item['start_seconds'])} {item['title']}" for item in chapters]
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def create_contact_sheet(scene_paths: list[Path], output_path: Path, title: str) -> None:
    if not scene_paths:
        raise ValueError("Contact sheet requires at least one scene image.")
    columns, thumb_w, thumb_h, row_h = 3, 600, 338, 390
    rows = math.ceil(len(scene_paths) / columns)
    sheet = Image.new("RGB", (columns * 620, rows * row_h + 100), "#101722")
    draw = ImageDraw.Draw(sheet)
    title_font = ImageFont.truetype(str(font_path(True)), 34)
    label_font = ImageFont.truetype(str(font_path(True)), 20)
    draw.text((40, 28), "CLIPO LONG-FORM QA  /  " + title[:70], font=title_font, fill="#f3f5f8")
    for index, scene_path in enumerate(scene_paths):
        x = 20 + (index % columns) * 620
        y = 90 + (index // columns) * row_h
        image = Image.open(scene_path).convert("RGB")
        image.thumbnail((thumb_w, thumb_h))
        sheet.paste(image, (x, y))
        draw.text((x, y + thumb_h + 8), f"SCÈNE {index + 1:02d}", font=label_font, fill="#a6cfc9")
    sheet.save(output_path, quality=88, optimize=True)


def sha256(path: Path) -> str:
    import hashlib
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def render(title: str, script_path: Path, output: Path, music_path: Path | None = None,
           visual_style: str = "editorial", voice_direction: str = "documentary",
           brand_name: str = "CLIPO") -> dict:
    if visual_style not in {"editorial", "illustration", "archive", "storytelling", "minimal"}:
        raise ValueError("Unsupported long-form visual style.")
    if voice_direction not in {"documentary", "pedagogical", "dynamic", "neutral"}:
        raise ValueError("Unsupported French narration direction.")
    os.environ["CLIPO_VOICE_DIRECTION"] = voice_direction
    raw = script_path.read_text(encoding="utf-8-sig")
    chapters = parse_chapters(raw)
    total_words = sum(count_narration_words(ch["text"]) for ch in chapters)
    output.mkdir(parents=True, exist_ok=True)
    work = output / "work"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    scenes = []
    for chapter_index, chapter in enumerate(chapters, 1):
        for chunk in narration_chunks(chapter["text"]):
            scenes.append({"chapter": chapter["title"], "chapter_index": chapter_index, "text": chunk})
    if not scenes:
        raise ValueError("No renderable narration scenes were produced.")
    brand_name = " ".join(str(brand_name or "CLIPO").split())[:48] or "CLIPO"
    PHOTO_CACHE.clear()
    PHOTO_USED.clear()
    photo_dir = work / "photos"
    chapter_photos: dict[int, dict] = {}
    for chapter_index, chapter in enumerate(chapters, 1):
        query = (title + " " + chapter["title"]).strip()
        photo = fetch_licensed_photo(chapter["title"], photo_dir, chapter_index,
                                     context=title + " " + chapter["title"],
                                     visual_prompt=query)
        if photo:
            chapter_photos[chapter_index] = photo
    clip_paths: list[Path] = []
    subtitle_cues: list[str] = []
    chapter_records = []
    cursor = 0.0
    for idx, scene in enumerate(scenes, 1):
        wav = work / f"voice-{idx:03d}.wav"
        duration = synthesize(scene["text"], wav, chunks=[scene["text"]])
        words = scene["text"].split()
        spoken_words = count_narration_words(scene["text"])
        wpm = spoken_words * 60.0 / duration
        if not 125 <= wpm <= 150:
            raise RuntimeError(f"Scene {idx} narration outside 125–150 WPM ({wpm:.1f}).")
        image = work / f"scene-{idx:03d}.png"
        photo_record = chapter_photos.get(scene["chapter_index"])
        photo_path = Path(photo_record["path"]) if photo_record else None
        photo_credit = ""
        if photo_record:
            photo_credit = " · ".join(str(photo_record.get(key) or "") for key in ("title", "artist", "license") if photo_record.get(key))
        draw_card(image, title, scene["chapter"], scene["text"], idx, len(scenes), visual_style, photo_path, brand_name, photo_credit)
        clip = work / f"scene-{idx:03d}.mp4"
        vf = f"zoompan=z='min(zoom+0.00012,1.035)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={WIDTH}x{HEIGHT}:fps={FPS},format=yuv420p"
        subprocess.run(["ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(image), "-i", str(wav),
                        "-t", f"{duration:.3f}", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "20", "-c:a", "aac", "-b:a", "160k", "-shortest", str(clip)],
                       check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        clip_paths.append(clip)
        # Phrase-level subtitles are timed against the measured native WAV duration.
        groups = re.findall(r"\S+(?:\s+\S+){0,5}", scene["text"])
        total_tokens = max(1, len(groups))
        elapsed = 0.0
        for group in groups:
            share = duration / total_tokens
            subtitle_cues.extend([str(len(subtitle_cues) // 4 + 1),
                                  f"{stamp(cursor + elapsed)} --> {stamp(cursor + elapsed + share)}",
                                  group.strip(), ""])
            elapsed += share
        if not chapter_records or chapter_records[-1]["title"] != scene["chapter"]:
            chapter_records.append({"title": scene["chapter"], "start_seconds": round(cursor, 3)})
        cursor += duration
        print(f"Rendered scene {idx}/{len(scenes)} — {wpm:.1f} WPM", flush=True)
    srt = output / "subtitles.srt"
    srt.write_text("\n".join(subtitle_cues), encoding="utf-8")
    concat_file = work / "concat.txt"
    concat_file.write_text("".join(f"file '{p.as_posix()}'\n" for p in clip_paths), encoding="utf-8")
    joined = work / "joined.mp4"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-c", "copy", str(joined)],
                   check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    final = output / "clipo-longform.mp4"
    subtitle_filter = "subtitles=" + str(srt.resolve()).replace("\\", "/").replace(":", "\\:")
    if music_path:
        if not music_path.is_file():
            raise ValueError("The optional music asset does not exist.")
        command = ["ffmpeg", "-y", "-i", str(joined), "-stream_loop", "-1", "-i", str(music_path),
                   "-vf", subtitle_filter, "-filter_complex", "[0:a]volume=1[voice];[1:a]volume=0.025[music];[voice][music]amix=inputs=2:duration=first:normalize=0[aout]",
                   "-map", "0:v", "-map", "[aout]", "-c:v", "libx264", "-preset", "fast", "-crf", "18",
                   "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(final)]
    else:
        command = ["ffmpeg", "-y", "-i", str(joined), "-vf", subtitle_filter, "-map", "0:v", "-map", "0:a",
                   "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-c:a", "aac", "-b:a", "192k",
                   "-movflags", "+faststart", str(final)]
    subprocess.run(command, check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    media = probe(final)
    if media["width"] != WIDTH or media["height"] != HEIGHT or media["video_codec"] != "h264" or media["audio_codec"] != "aac":
        raise RuntimeError(f"Unexpected long-form technical profile: {media}")
    if not MIN_SECONDS <= media["duration_seconds"] <= MAX_SECONDS:
        raise RuntimeError(f"Rendered duration must be 3–10 minutes; got {media['duration_seconds']:.1f}s.")
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(final), "-f", "null", "-"], check=True,
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    vtt = output / "subtitles.vtt"
    subtitle_cue_count = write_vtt(srt, vtt)
    chapters_file = output / "chapters.txt"
    write_chapters(chapter_records, chapters_file)
    contact_sheet = output / "verification-contact-sheet.jpg"
    scene_images = [work / f"scene-{idx:03d}.png" for idx in range(1, len(scenes) + 1)]
    create_contact_sheet(scene_images, contact_sheet, title)
    visual_credits = [{key: value for key, value in item.items() if key != "path"} for item in chapter_photos.values()]
    credits_path = output / "credits.txt"
    credits_lines = [brand_name + " — VISUAL SOURCES"]
    for item in visual_credits:
        credits_lines.append(f"{item.get('title', 'Visuel')} — {item.get('artist', 'auteur non indiqué')} — {item.get('license', 'licence non indiquée')} — {item.get('source', '')}")
    credits_path.write_text("\n".join(credits_lines) + "\n", encoding="utf-8")
    metadata = {"title": title, "brand_name": brand_name, "format": "long-form", "aspect_ratio": "16:9", "resolution": "1920x1080",
                "duration_seconds": round(media["duration_seconds"], 3), "word_count": total_words,
                "chapters": chapter_records, "scenes": len(scenes), "voice": "VoxCPM2 French; native speed; no time-stretch",
                "voice_direction": voice_direction, "visual_style": visual_style,
                "subtitle_cues": subtitle_cue_count, "chapters_file": chapters_file.name,
                "contact_sheet": contact_sheet.name,
                "voice_wpm_range": "125–150", "subtitles": "SRT burned in and delivered separately",
                "music": "user-supplied licensed file" if music_path else "none",
                "visuals": "Licensed Wikimedia Commons chapter imagery where relevant and licence checks pass; original editorial cards otherwise",
                "visual_credits": visual_credits, "visual_source_count": len(visual_credits),
                "credits_file": credits_path.name, "upload_status": "NOT_UPLOADED",
                "human_review_required": True, **media}
    metadata_path = output / "metadata.json"
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    verification = {
        "status": "PASS", "human_review_required": True, "video_sha256": sha256(final),
        "metadata_sha256": sha256(metadata_path), "duration_seconds": round(media["duration_seconds"], 3),
        "resolution": f"{WIDTH}x{HEIGHT}", "video_codec": media["video_codec"], "audio_codec": media["audio_codec"],
        "checks": {"video_stream": True, "audio_stream": True, "full_decode": True,
                   "duration_3_to_10_minutes": True, "narration_wpm_125_to_150": True,
                   "subtitles_burned_in": True, "subtitle_sidecars": ["srt", "vtt"],
                   "chapter_markers": True, "visual_contact_sheet": True},
        "publication_status": "NOT_PUBLISHED"
    }
    (output / "verification-report.json").write_text(json.dumps(verification, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "approval.json").write_text(json.dumps({
        "approved": False, "reviewer": None, "reviewed_at": None, "privacy_status": "private",
        "video_sha256": verification["video_sha256"], "metadata_sha256": verification["metadata_sha256"],
        "note": "Human review required. This file is intentionally unapproved."
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(metadata, ensure_ascii=False, indent=2))
    return metadata


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--title", required=True)
    parser.add_argument("--brand-name", default=os.environ.get("CLIPO_BRAND_NAME", "CLIPO"))
    parser.add_argument("--script", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "longform-output")
    parser.add_argument("--music", type=Path)
    parser.add_argument("--style", choices=("editorial", "illustration", "archive", "storytelling", "minimal"), default="editorial")
    parser.add_argument("--voice-direction", choices=("documentary", "pedagogical", "dynamic", "neutral"), default="documentary")
    args = parser.parse_args()
    render(args.title, args.script, args.output, args.music, args.style, args.voice_direction, args.brand_name)


if __name__ == "__main__":
    main()
