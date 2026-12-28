#!/usr/bin/env python3
"""Native 16:9 French long-form renderer for Wealth Factory."""
from __future__ import annotations
import argparse, json, os, re, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "long-form-output"
W, H = 1920, 1080
NAVY, PANEL = (9, 22, 43), (19, 39, 67)
WHITE, MUTED = (245, 248, 252), (171, 190, 211)
ORANGE, BLUE, GOLD = (245, 155, 55), (73, 158, 219), (230, 190, 105)

def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/{name}", size)

def words(text):
    return re.findall(r"\b[\wÀ-ÿ'-]+\b", text or "")

def split_sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]

def make_scenes(item):
    scenes, current, count = [], [], 0
    for sentence in split_sentences(item["script"]):
        n = len(words(sentence))
        if current and count + n > 62:
            scenes.append(" ".join(current)); current, count = [], 0
        current.append(sentence); count += n
    if current: scenes.append(" ".join(current))
    return scenes

def validate_item(item):
    if not isinstance(item, dict):
        raise ValueError("Chaque vidéo doit être un objet JSON.")
    for key in ("title", "hook", "script", "cta"):
        if not isinstance(item.get(key), str) or not item[key].strip():
            raise ValueError(f"Champ obligatoire absent ou vide : {key}")
    body = len(words(item["script"]))
    if body < 680 or body > 1350:
        raise ValueError(f"Le script doit contenir 680 à 1 350 mots (actuellement {body}).")
    if len(item["title"]) > 90 or len(item["hook"].split()) < 8:
        raise ValueError("Titre trop long ou accroche trop courte.")
    return len(words(item["hook"] + " " + item["script"] + " " + item["cta"]))

def wrap_text(draw, text, fnt, max_width):
    result, line = [], ""
    for word in text.split():
        candidate = (line + " " + word).strip()
        if draw.textbbox((0, 0), candidate, font=fnt)[2] <= max_width:
            line = candidate
        else:
            if line: result.append(line)
            line = word
    if line: result.append(line)
    return result

def draw_scene(path, text, index, total, series):
    im = Image.new("RGB", (W, H), NAVY); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 18, H), fill=ORANGE)
    d.text((92, 54), "WEALTH FACTORY  /  FINANCES EN CLAIR", font=font(24, True), fill=GOLD)
    d.text((92, 104), series[:70], font=font(18), fill=MUTED)
    d.rounded_rectangle((92, 164, 1828, 174), radius=5, fill=(38, 58, 84))
    d.rounded_rectangle((92, 164, 92 + int(1736 * (index + 1) / max(total, 1)), 174), radius=5, fill=ORANGE)
    d.text((92, 220), f"{index + 1:02d}", font=font(70, True), fill=ORANGE)
    d.text((220, 244), "POINT CLÉ", font=font(22, True), fill=BLUE)
    y = 310
    for line in wrap_text(d, text, font(38, True), 1040)[:7]:
        d.text((112, y), line, font=font(38, True), fill=WHITE); y += 61
    d.rounded_rectangle((1285, 270, 1805, 855), radius=28, fill=PANEL, outline=(55, 84, 116), width=3)
    lower = text.lower()
    if any(k in lower for k in ("budget", "dépense", "revenu", "épargne", "argent")):
        labels, vals = ["ENTRÉES", "ESSENTIEL", "PROJETS", "MARGE"], [0.88, 0.63, 0.42, 0.25]
    elif any(k in lower for k in ("risque", "dette", "crédit", "taux")):
        labels, vals = ["RISQUE", "COÛT", "DURÉE", "MARGE"], [0.82, 0.69, 0.55, 0.31]
    else:
        labels, vals = ["COMPRENDRE", "MESURER", "AGIR", "SUIVRE"], [0.9, 0.72, 0.56, 0.38]
    d.text((1330, 315), "REPÈRES", font=font(25, True), fill=GOLD)
    for j, (label, val) in enumerate(zip(labels, vals)):
        yy = 400 + j * 100
        d.text((1330, yy), label, font=font(17, True), fill=MUTED)
        d.rounded_rectangle((1330, yy + 34, 1755, yy + 57), radius=10, fill=(40, 61, 87))
        d.rounded_rectangle((1330, yy + 34, 1330 + int(425 * val), yy + 57), radius=10, fill=ORANGE if j == index % 4 else BLUE)
    d.text((92, 935), "UNE MÉTHODE CLAIRE. DES CHOIX ÉCLAIRÉS.", font=font(19, True), fill=MUTED)
    d.text((1740, 935), f"{index + 1}/{total}", font=font(19, True), fill=GOLD)
    im.save(path)

def make_srt(text, duration, path):
    tokens = words(text); groups = [" ".join(tokens[i:i+7]) for i in range(0, len(tokens), 7)]
    weights = [max(1, len(words(g))) for g in groups]; total = sum(weights)
    def stamp(t):
        ms = int(round(t * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
    blocks, cursor = [], 0.0
    for i, (group, weight) in enumerate(zip(groups, weights), 1):
        end = duration * sum(weights[:i]) / total
        blocks.append(f"{i}\n{stamp(cursor)} --> {stamp(end)}\n{group}"); cursor = end
    path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")

def run(cmd):
    subprocess.run(cmd, check=True)

def render(item, index):
    validate_item(item); OUT.mkdir(parents=True, exist_ok=True)
    folder = OUT / f"video-{index:02d}"
    if folder.exists():
        import shutil; shutil.rmtree(folder)
    folder.mkdir(parents=True)
    narration = item["hook"].strip() + " " + item["script"].strip() + " " + item["cta"].strip()
    audio = folder / "narration.mp3"
    import asyncio, edge_tts
    voice = os.environ.get("CLIPO_VOICE_ID", "fr-FR-HenriNeural")
    rate = os.environ.get("CLIPO_VOICE_RATE", "-2%")
    async def speak():
        await edge_tts.Communicate(narration, voice, rate=rate).save(str(audio))
    asyncio.run(speak())
    probe = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(audio)], text=True))
    duration = float(probe["format"]["duration"])
    if not 300 <= duration <= 600:
        raise ValueError(f"Durée de narration hors cible : {duration:.1f}s (attendu 300–600s).")
    scene_texts = [item["hook"].strip()] + make_scenes(item) + [item["cta"].strip()]
    weights = [max(1, len(words(x))) for x in scene_texts]; weight_total = sum(weights)
    list_path = folder / "scenes.txt"; entries = []
    for i, (scene, weight) in enumerate(zip(scene_texts, weights)):
        png = folder / f"scene-{i:03d}.png"
        draw_scene(png, scene, i, len(scene_texts), item.get("series", "FINANCES PERSONNELLES"))
        entries.append(f"file '{png.resolve()}'\nduration {duration * weight / weight_total:.6f}\n")
    entries.append(f"file '{(folder / f'scene-{len(scene_texts)-1:03d}.png').resolve()}'\n")
    list_path.write_text("".join(entries), encoding="utf-8")
    video = folder / "clipo-video.mp4"
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(list_path), "-i", str(audio),
         "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-profile:v", "high",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
         "-shortest", "-movflags", "+faststart", str(video)])
    thumb = folder / "thumbnail.jpg"
    draw_scene(thumb, item["hook"], 0, 1, "WEALTH FACTORY — VIDÉO LONGUE")
    with Image.open(thumb) as image:
        image.resize((1280, 720), Image.Resampling.LANCZOS).save(thumb, quality=94)
    make_srt(narration, duration, folder / "subtitles.srt")
    metadata = {"title": item["title"], "description": item.get("description", ""), "format": "YouTube long-form native landscape",
      "resolution": "1920x1080", "aspect_ratio": "16:9", "fps": 30, "duration_seconds": round(duration, 2),
      "voice": voice, "word_count": len(words(narration)),
      "visual_method": "Native 1920x1080 landscape scenes; no portrait source or blurred side-fill.",
      "publication": "draft release only; never uploaded to YouTube by this workflow."}
    (folder / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    (folder / "credits.txt").write_text("Visuels : illustrations et graphiques originaux générés par Clipo.\nVoix : Edge TTS, voix française indiquée dans metadata.json.\n", encoding="utf-8")
    result = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_name,width,height,sample_rate", "-of", "json", str(video)], text=True))
    streams = result.get("streams", []); v = next((x for x in streams if x.get("codec_name") == "h264"), None); a = next((x for x in streams if x.get("codec_name") == "aac"), None)
    actual = float(result.get("format", {}).get("duration", 0))
    if not v or (v.get("width"), v.get("height")) != (1920, 1080):
        raise ValueError("Contrôle final refusé : master non 1920x1080.")
    if not a or a.get("sample_rate") != "48000" or not 300 <= actual <= 600:
        raise ValueError(f"Contrôle final audio/durée refusé : {actual:.1f}s.")
    return {"title": item["title"], "folder": folder.name, "duration_seconds": round(actual, 2), "resolution": "1920x1080"}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=os.environ.get("LONG_FORM_JSON", ""))
    args = parser.parse_args()
    if args.input.strip():
        batch = json.loads(args.input)
    else:
        default_brief = ROOT / "briefs" / "default_long_form_fr.json"
        if not default_brief.is_file():
            raise SystemExit("Aucun JSON fourni et brief long format par défaut introuvable.")
        batch = json.loads(default_brief.read_text(encoding="utf-8"))
    if not isinstance(batch, list) or not 1 <= len(batch) <= 2: raise SystemExit("Le lot doit contenir 1 ou 2 vidéos longues.")
    results = [render(item, i) for i, item in enumerate(batch, 1)]
    (OUT / "index.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
