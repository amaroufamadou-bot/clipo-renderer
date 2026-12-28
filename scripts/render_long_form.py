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
    # Alternating editorial compositions: full-bleed typography, data cards and split layouts.
    accent = [ORANGE, BLUE, GOLD, (78, 190, 160)][index % 4]
    d.rectangle((0, 0, W, 14), fill=accent)
    d.text((84, 48), "WEALTH FACTORY", font=font(24, True), fill=GOLD)
    d.text((84, 84), series[:64].upper(), font=font(17, True), fill=MUTED)
    d.rounded_rectangle((84, 132, 1836, 140), radius=4, fill=(38, 58, 84))
    d.rounded_rectangle((84, 132, 84 + int(1752 * (index + 1) / max(total, 1)), 140), radius=4, fill=accent)
    clean = re.sub(r"[^A-Za-zÀ-ÿ0-9€% ]", " ", text)
    tokens = clean.split()
    keyword = max(tokens, key=len).upper()[:18] if tokens else "ARGENT"
    lower = text.lower()
    if index % 3 == 0:
        # Cinematic title card
        d.text((88, 220), f"{index + 1:02d}", font=font(112, True), fill=accent)
        d.text((92, 370), "À RETENIR", font=font(25, True), fill=GOLD)
        y = 445
        for line in wrap_text(d, text, font(43, True), 1180)[:5]:
            d.text((92, y), line, font=font(43, True), fill=WHITE); y += 68
        d.rounded_rectangle((1430, 250, 1815, 800), radius=34, fill=PANEL, outline=accent, width=3)
        d.text((1470, 335), "LE MOT CLÉ", font=font(19, True), fill=MUTED)
        d.text((1465, 430), keyword[:10], font=font(42, True), fill=accent)
        d.text((1465, 510), keyword[10:], font=font(30, True), fill=WHITE)
        d.ellipse((1515, 610, 1730, 825), outline=accent, width=12)
        d.arc((1515, 610, 1730, 825), 210, 330, fill=GOLD, width=16)
    elif index % 3 == 1:
        # Editorial split screen
        d.rectangle((0, 175, 760, 1080), fill=(13, 31, 55))
        d.text((88, 250), "DÉCRYPTAGE", font=font(23, True), fill=accent)
        d.text((84, 340), keyword, font=font(58, True), fill=WHITE)
        d.text((88, 440), f"ÉTAPE {index + 1:02d}", font=font(22, True), fill=GOLD)
        y = 520
        for line in wrap_text(d, text, font(29, True), 600)[:7]:
            d.text((88, y), line, font=font(29, True), fill=WHITE); y += 48
        d.rounded_rectangle((850, 255, 1805, 850), radius=28, fill=PANEL, outline=(55, 84, 116), width=3)
        d.text((925, 315), "LES CHIFFRES À SUIVRE", font=font(25, True), fill=GOLD)
        labels = ["REVENUS", "CHARGES", "OBJECTIFS"]
        vals = [0.86, 0.58, 0.34]
        for j, (label, val) in enumerate(zip(labels, vals)):
            yy = 435 + j * 125
            d.text((925, yy), label, font=font(21, True), fill=MUTED)
            d.rounded_rectangle((925, yy + 42, 1715, yy + 72), radius=14, fill=(40, 61, 87))
            d.rounded_rectangle((925, yy + 42, 925 + int(790 * val), yy + 72), radius=14, fill=[ORANGE, BLUE, GOLD][j])
    else:
        # Oversized statement with a visual meter
        d.text((90, 225), "CE QU'IL FAUT COMPRENDRE", font=font(22, True), fill=accent)
        y = 310
        for line in wrap_text(d, text, font(40, True), 1450)[:6]:
            d.text((90, y), line, font=font(40, True), fill=WHITE); y += 65
        d.rounded_rectangle((90, 790, 1815, 890), radius=22, fill=PANEL, outline=(55, 84, 116), width=2)
        d.text((125, 820), keyword, font=font(28, True), fill=accent)
        d.rounded_rectangle((560, 827, 1755, 854), radius=13, fill=(40, 61, 87))
        d.rounded_rectangle((560, 827, 560 + int(1195 * ((index % 7) + 3) / 10), 854), radius=13, fill=accent)
    d.text((90, 1000), "UNE MÉTHODE CLAIRE. DES CHOIX ÉCLAIRÉS.", font=font(18, True), fill=MUTED)
    d.text((1740, 1000), f"{index + 1}/{total}", font=font(18, True), fill=GOLD)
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
    voice = os.environ.get("CLIPO_VOICE_ID", "fr-FR-RemyMultilingualNeural")
    rate = os.environ.get("CLIPO_VOICE_RATE", "+6%")
    async def speak():
        await edge_tts.Communicate(narration, voice, rate=rate).save(str(audio))
    asyncio.run(speak())
    probe = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(audio)], text=True))
    duration = float(probe["format"]["duration"])
    if not 300 <= duration <= 600:
        raise ValueError(f"Durée de narration hors cible : {duration:.1f}s (attendu 300–600s).")
    scene_texts = [item["hook"].strip()] + make_scenes(item) + [item["cta"].strip()]
    weights = [max(1, len(words(x))) for x in scene_texts]; weight_total = sum(weights)
    concat_path = folder / "motion-scenes.txt"; entries = []
    for i, (scene, weight) in enumerate(zip(scene_texts, weights)):
        png = folder / f"scene-{i:03d}.png"
        draw_scene(png, scene, i, len(scene_texts), item.get("series", "FINANCES PERSONNELLES"))
        scene_duration = duration * weight / weight_total
        clip = folder / f"motion-{i:03d}.mp4"
        direction = 1 if i % 2 == 0 else -1
        zoom = "min(zoom+0.00035,1.075)"
        x_expr = "iw/2-(iw/zoom/2)" if direction == 1 else "iw/2-(iw/zoom/2)+((iw-iw/zoom)/5)"
        vf = (f"zoompan=z='{zoom}':x='{x_expr}':y='ih/2-(ih/zoom/2)':d=1:s=1920x1080:fps=30,"
              f"fade=t=in:st=0:d=0.25,fade=t=out:st={max(0.1, scene_duration-0.25):.3f}:d=0.25,format=yuv420p")
        run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-loop", "1", "-framerate", "30",
             "-i", str(png), "-t", f"{scene_duration:.3f}", "-vf", vf, "-an",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(clip)])
        entries.append(f"file '{clip.resolve()}'\n")
    concat_path.write_text("".join(entries), encoding="utf-8")
    video = folder / "clipo-video.mp4"
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_path), "-i", str(audio),
         "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-profile:v", "high",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
         "-shortest", "-movflags", "+faststart", str(video)])
    thumb = folder / "thumbnail.jpg"
    draw_scene(thumb, item["hook"], 0, 1, "WEALTH FACTORY — VIDÉO LONGUE")
    with Image.open(thumb) as image:
        image.resize((1280, 720), Image.Resampling.LANCZOS).save(thumb, quality=94)
    make_srt(narration, duration, folder / "subtitles.srt")
    metadata = {"title": item["title"], "description": item.get("description", ""), "format": "YouTube long-form native landscape",
      "resolution": "1920x1080", "aspect_ratio": "16:9", "fps": 30, "duration_seconds": round(duration, 2),
      "voice": voice, "voice_rate": rate, "word_count": len(words(narration)),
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
