#!/usr/bin/env python3
"""Clipo cloud renderer: French Piper narration + motion-designed 9:16 MP4."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import wave
from pathlib import Path
from textwrap import wrap

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).parent
OUT = ROOT / "output"
MODEL = ROOT / "models" / "fr_FR-siwis-medium.onnx"
WIDTH, HEIGHT, FPS = 1080, 1920, 30

PALETTES = {
    "navy-gold": ((5, 13, 28), (13, 31, 54), (224, 181, 91), (244, 241, 232)),
    "editorial": ((17, 18, 22), (40, 40, 44), (232, 224, 204), (250, 248, 242)),
    "terminal": ((3, 18, 18), (8, 39, 34), (82, 225, 168), (224, 247, 237)),
}


def run(args: list[str], *, input_text: str | None = None) -> None:
    subprocess.run(args, input=input_text, text=True, check=True)


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/{name}", size)


def clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def split_script(script: str) -> list[str]:
    blocks = [clean_text(x) for x in re.split(r"\n+|(?<=[.!?])\s+(?=[A-ZÀ-ÖØ-Þ0-9])", script) if clean_text(x)]
    # Keep phrases short enough to be legible and to align subtitles with speech.
    result: list[str] = []
    for block in blocks:
        if len(block) <= 210:
            result.append(block)
        else:
            sentences = re.split(r"(?<=[.!?])\s+", block)
            result.extend(clean_text(x) for x in sentences if clean_text(x))
    return result


def make_card(path: Path, text: str, index: int, total: int, title: str, style: str) -> None:
    top, bottom, accent, foreground = PALETTES.get(style, PALETTES["navy-gold"])
    image = Image.new("RGB", (WIDTH, HEIGHT), top)
    # Draw one horizontal line per row: same gradient, far less Python work.
    draw = ImageDraw.Draw(image, "RGBA")
    for y in range(HEIGHT):
        t = y / HEIGHT
        color = tuple(int(top[c] * (1 - t) + bottom[c] * t) for c in range(3))
        draw.line((0, y, WIDTH, y), fill=color)
    draw.ellipse((650, 140, 1320, 810), outline=(*accent, 55), width=3)
    draw.ellipse((740, 230, 1230, 720), outline=(*accent, 35), width=2)
    draw.rounded_rectangle((76, 82, 1004, 178), radius=30, fill=(*accent, 25), outline=(*accent, 90), width=2)
    draw.text((112, 111), "CLIPO  /  FINANCE EXPLAINED", font=font(30, True), fill=(*accent, 255))
    draw.text((82, 250), f"{index:02d}  /  {total:02d}", font=font(30, True), fill=(*accent, 255))
    # Title stays small and consistent; narration is the main visual.
    title_lines = wrap(title.upper(), width=31)[:2]
    y = 330
    for line in title_lines:
        draw.text((82, y), line, font=font(36, True), fill=(*foreground, 210))
        y += 52
    draw.rounded_rectangle((78, 650, 1002, 1460), radius=38, fill=(0, 0, 0, 78), outline=(*accent, 70), width=2)
    lines = wrap(text, width=29)
    # Keep on-screen subtitles readable and avoid overflow.
    if len(lines) > 9:
        lines = lines[:8] + ["…"]
    text_font = font(54, True)
    line_height = 78
    total_h = len(lines) * line_height
    y = 1055 - total_h // 2
    for line in lines:
        box = draw.textbbox((0, 0), line, font=text_font)
        x = (WIDTH - (box[2] - box[0])) // 2
        draw.text((x, y), line, font=text_font, fill=(*foreground, 255), stroke_width=1, stroke_fill=(0, 0, 0, 100))
        y += line_height
    draw.rounded_rectangle((78, 1665, 1002, 1675), radius=5, fill=(*accent, 230))
    draw.text((82, 1730), "APPRENDS  •  COMPRENDS  •  AGIS", font=font(27, True), fill=(*foreground, 180))
    image.save(path, quality=94)


def synthesize(text: str, target: Path) -> float:
    run(
        ["piper", "--model", str(MODEL), "--output_file", str(target)],
        input_text=text,
    )
    with wave.open(str(target), "rb") as wav:
        return wav.getnframes() / float(wav.getframerate())


def main() -> None:
    title = clean_text(os.environ.get("VIDEO_TITLE", "Finance"))
    hook = clean_text(os.environ.get("VIDEO_HOOK", ""))
    script = os.environ.get("VIDEO_SCRIPT", "").strip()
    cta = clean_text(os.environ.get("VIDEO_CTA", "Abonne-toi pour la suite."))
    style = os.environ.get("VIDEO_STYLE", "navy-gold")

    if not MODEL.exists() or not Path(str(MODEL) + ".json").exists():
        raise SystemExit("Voix française Piper absente : téléchargement du modèle incomplet.")
    if not hook or not script or not cta:
        raise SystemExit("Le titre, l'accroche, le script et le CTA sont obligatoires.")

    words = re.findall(r"\b[\wÀ-ÿ'-]+\b", hook + " " + script + " " + cta)
    if len(words) < 110:
        raise SystemExit(f"Script trop court ({len(words)} mots). Fournis au moins 110 mots pour viser une vidéo de 60 secondes.")

    OUT.mkdir(exist_ok=True)
    work = OUT / "work"
    work.mkdir(exist_ok=True)
    segments = [("HOOK", hook)] + [("SCRIPT", x) for x in split_script(script)] + [("CTA", cta)]
    if len(segments) < 3:
        raise SystemExit("Le script doit contenir plusieurs phrases.")

    durations: list[float] = []
    wavs: list[Path] = []
    images: list[Path] = []
    total = len(segments)
    for i, (kind, text) in enumerate(segments, start=1):
        wav_path = work / f"voice-{i:03d}.wav"
        image_path = work / f"scene-{i:03d}.jpg"
        duration = synthesize(text, wav_path)
        make_card(image_path, text, i, total, title, style)
        durations.append(duration)
        wavs.append(wav_path)
        images.append(image_path)

    raw_total = sum(durations)
    if raw_total < 52:
        raise SystemExit(
            f"Voix trop courte ({raw_total:.1f} s). Ajoute du contenu : vise 130 à 160 mots parlés pour une vidéo d'au moins 60 secondes."
        )
    if raw_total < 60:
        # A modest tempo adjustment (at most ~13%) avoids padding the video with silence.
        factor = raw_total / 60.0
        for i, wav_path in enumerate(wavs):
            adjusted = work / f"slow-{i:03d}.wav"
            run(["ffmpeg", "-y", "-i", str(wav_path), "-filter:a", f"atempo={factor:.4f}", str(adjusted)])
            wavs[i] = adjusted
            with wave.open(str(adjusted), "rb") as wav:
                durations[i] = wav.getnframes() / float(wav.getframerate())

    if sum(durations) < 59.5:
        raise SystemExit("La narration générée reste sous 60 secondes. Allonge légèrement le script puis relance.")

    clips: list[Path] = []
    subtitles: list[str] = []
    cursor = 0.0
    for i, ((kind, text), wav_path, image_path, duration) in enumerate(zip(segments, wavs, images, durations), start=1):
        clip = work / f"clip-{i:03d}.mp4"
        frames = max(1, round(duration * FPS))
        # A gentle zoom provides motion without stock footage or external paid APIs.
        vf = f"zoompan=z='min(zoom+0.00035,1.045)':d=1:s={WIDTH}x{HEIGHT}:fps={FPS},format=yuv420p"
        run([
            "ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(image_path),
            "-i", str(wav_path), "-t", f"{duration:.3f}", "-vf", vf,
            "-frames:v", str(frames), "-c:v", "libx264", "-preset", "veryfast",
            "-crf", "21", "-c:a", "aac", "-b:a", "160k", "-shortest", str(clip)
        ])
        clips.append(clip)
        start = cursor
        end = cursor + duration
        def stamp(seconds: float) -> str:
            ms = round(seconds * 1000)
            h, ms = divmod(ms, 3_600_000)
            m, ms = divmod(ms, 60_000)
            s, ms = divmod(ms, 1000)
            return f"{h:02}:{m:02}:{s:02},{ms:03}"
        subtitles.extend([str(len(subtitles) + 1), f"{stamp(start)} --> {stamp(end)}", text, ""])
        cursor = end

    concat_file = work / "concat.txt"
    concat_file.write_text("".join(f"file '{p.as_posix()}'\n" for p in clips), encoding="utf-8")
    final = OUT / "clipo-video.mp4"
    run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(final)
    ])
    (OUT / "subtitles.srt").write_text("\n".join(subtitles), encoding="utf-8")
    metadata = {
        "title": title,
        "duration_seconds": round(cursor, 2),
        "resolution": "1080x1920",
        "fps": FPS,
        "format": "MP4 / H.264 + AAC",
        "voice": "Piper fr_FR-siwis-medium (CC BY 4.0)",
        "voice_attribution": "SIWIS French Speech Synthesis Database, J. Yamagishi et al., University of Edinburgh, 2017, CC BY 4.0, https://doi.org/10.7488/ds/1705",
        "scenes": len(segments),
        "word_count": len(words),
        "style": style,
        "subtitles": "phrase-level SRT + burned-in scene captions",
    }
    (OUT / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(metadata, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        print(f"Erreur moteur vidéo : {exc}", file=sys.stderr)
        raise
