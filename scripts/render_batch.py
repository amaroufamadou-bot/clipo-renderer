#!/usr/bin/env python3
"""Render a bounded batch of Clipo videos on one GitHub Actions runner."""
import json, os, re, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
DEST = ROOT / "batch-output"
MAX_BATCH = 5

def words(text):
    return re.findall(r"\b[\wÀ-ÿ'-]+\b", text or "")

def srt_seconds(value):
    h, m, rest = value.split(":")
    sec, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000

def validate_srt(path, duration):
    raw = path.read_text(encoding="utf-8").strip()
    blocks = re.split(r"\n\s*\n", raw)
    previous_end = -1.0
    count = 0
    for block in blocks:
        lines = block.splitlines()
        if len(lines) < 3 or "-->" not in lines[1]:
            raise SystemExit("Sous-titres: bloc SRT mal formé.")
        start_text, end_text = [x.strip() for x in lines[1].split("-->")]
        start, end = srt_seconds(start_text), srt_seconds(end_text)
        if end <= start or start < previous_end - 0.02 or end > duration + 0.5:
            raise SystemExit("Sous-titres: horodatage invalide, chevauchement ou dépassement vidéo.")
        if len(" ".join(lines[2:])) > 72:
            raise SystemExit("Sous-titres: ligne trop longue (plus de 72 caractères).")
        previous_end = end
        count += 1
    if count < 5:
        raise SystemExit("Sous-titres: trop peu de segments.")

def validate_loudness(video_path, idx):
    report = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(video_path), "-af", "ebur128=framelog=verbose", "-f", "null", "-"],
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=True
    ).stdout
    integrated = re.findall(r"\bI:\s*(-?\d+(?:\.\d+)?)\s*LUFS", report)
    if not integrated:
        raise SystemExit(f"Vidéo {idx}: mesure LUFS indisponible.")
    lufs = float(integrated[-1])
    if not -18.5 <= lufs <= -14.0:
        raise SystemExit(f"Vidéo {idx}: loudness hors cible ({lufs:.1f} LUFS).")
    print(f"Audio mesuré: {lufs:.1f} LUFS", flush=True)

def main():
    try:
        batch = json.loads(os.environ["BATCH_JSON"])
    except Exception as exc:
        raise SystemExit(f"BATCH_JSON invalide: {exc}")
    if not isinstance(batch, list) or not 1 <= len(batch) <= MAX_BATCH:
        raise SystemExit(f"Le lot doit contenir entre 1 et {MAX_BATCH} vidéos.")
    DEST.mkdir(exist_ok=True)
    results = []
    for idx, item in enumerate(batch, 1):
        if not isinstance(item, dict):
            raise SystemExit(f"Élément {idx}: objet attendu.")
        title = str(item.get("title", "")).strip()
        hook = str(item.get("hook", "")).strip()
        script = str(item.get("script", "")).strip()
        cta = str(item.get("cta", "Abonne-toi pour comprendre l'argent.")).strip()
        style = "explainer-2d"
        if not title or not hook or not cta or len(words(hook + " " + script + " " + cta)) < 110:
            raise SystemExit(f"Vidéo {idx}: titre, hook, CTA et au moins 110 mots requis.")
        if style not in ("explainer-2d", "navy-gold", "editorial", "terminal"):
            raise SystemExit(f"Vidéo {idx}: style non autorisé.")
        if OUT.exists():
            shutil.rmtree(OUT)
        env = os.environ.copy()
        env.update({
            "VIDEO_TITLE": title,
            "VIDEO_HOOK": hook,
            "VIDEO_SCRIPT": script,
            "VIDEO_CTA": cta,
            "VIDEO_STYLE": style,
        })
        print(f"\n=== CLIPO BATCH {idx}/{len(batch)}: {title} ===", flush=True)
        subprocess.run([sys.executable, str(ROOT / "render.py")], cwd=ROOT, env=env, check=True)
        target = DEST / f"video-{idx:02d}"
        target.mkdir(parents=True, exist_ok=True)
        for name in ("clipo-video.mp4", "subtitles.srt", "metadata.json", "credits.txt"):
            source = OUT / name
            if not source.exists() or source.stat().st_size == 0:
                raise SystemExit(f"Vidéo {idx}: fichier manquant {name}.")
            shutil.copy2(source, target / name)
        meta = json.loads((target / "metadata.json").read_text(encoding="utf-8"))
        if int(meta.get("word_count", 0)) < 110:
            raise SystemExit(f"Vidéo {idx}: contrôle qualité refusé, script trop court.")
        probe = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries",
            "format=duration:stream=codec_name,width,height,r_frame_rate,sample_rate",
            "-of", "json", str(target / "clipo-video.mp4")
        ], text=True))
        streams = probe.get("streams", [])
        video = next((s for s in streams if s.get("codec_name") == "h264"), None)
        audio = next((s for s in streams if s.get("codec_name") == "aac"), None)
        duration = float(probe.get("format", {}).get("duration", 0))
        if not video or video.get("width") != 1080 or video.get("height") != 1920 or video.get("r_frame_rate") != "30/1":
            raise SystemExit(f"Vidéo {idx}: contrôle qualité refusé, format vidéo incorrect.")
        if not audio or audio.get("sample_rate") != "48000" or not 50 <= duration <= 140:
            raise SystemExit(f"Vidéo {idx}: contrôle qualité refusé, audio ou durée incorrects.")
        if (target / "subtitles.srt").stat().st_size < 20:
            raise SystemExit(f"Vidéo {idx}: sous-titres absents.")
        validate_srt(target / "subtitles.srt", duration)
        validate_loudness(target / "clipo-video.mp4", idx)
        results.append({"index": idx, "title": title, "folder": target.name, **meta})
        print(f"VALIDÉ: {target / 'clipo-video.mp4'} ({meta.get('duration_seconds')} s)", flush=True)
    (DEST / "index.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nLOT TERMINÉ: {len(results)} vidéo(s).", flush=True)

if __name__ == "__main__":
    main()
