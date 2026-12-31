#!/usr/bin/env python3
"""Render and validate batches of Clipo videos."""
import concurrent.futures
from collections import Counter
import json, os, re, shutil, subprocess, sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "batch-output"
CACHE = ROOT / ".cache"
MUSIC_BED = CACHE / "clipo-music-bed-v3-620s.wav"
DEFAULT_BATCH_PATH = ROOT / "briefs" / "default_fr_batch.json"
MAX_BATCH = 5
MAX_WORKERS = 1


def words(text):
    return re.findall(r"\b[\wÀ-ÿ'-]+\b", text or "")


def load_batch(raw_json=None):
    if raw_json and raw_json.strip():
        source, source_name = raw_json, "BATCH_JSON"
    else:
        if not DEFAULT_BATCH_PATH.is_file():
            raise SystemExit(f"Lot par défaut introuvable : {DEFAULT_BATCH_PATH}")
        source = DEFAULT_BATCH_PATH.read_text(encoding="utf-8")
        source_name = str(DEFAULT_BATCH_PATH.relative_to(ROOT))
    try:
        batch = json.loads(source)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"{source_name} invalide : {exc}") from exc
    if not isinstance(batch, list) or not 1 <= len(batch) <= MAX_BATCH:
        raise SystemExit(f"{source_name} : le lot doit contenir entre 1 et {MAX_BATCH} vidéos.")
    for index, item in enumerate(batch, 1):
        if not isinstance(item, dict):
            raise SystemExit(f"Vidéo {index} : un objet JSON est attendu.")
        video_format = str(item.get("format", "short")).strip().lower()
        if video_format != "short":
            raise SystemExit(
                f"Vidéo {index} : le format « {video_format} » n'est pas activé. "
                "Le moteur actuel compose en portrait 1080x1920 ; le vrai rendu paysage 16:9 "
                "doit être développé et testé avant toute production longue."
            )
    return batch


def editorial_quality(title, hook, script, cta, video_format):
    """Deterministic editorial checks; advisory only, never a proxy for YouTube ranking."""
    all_words = words(" ".join((hook, script, cta)))
    hook_words = words(hook)
    sentences = [x.strip() for x in re.split(r"(?<=[.!?])\s+", script) if x.strip()]
    warnings = []
    generic = (
        "bonjour tout le monde", "salut tout le monde", "aujourd'hui nous allons",
        "dans cette vidéo nous allons", "bienvenue sur cette chaîne"
    )
    hook_norm = re.sub(r"[^a-z0-9à-ÿ]+", " ", hook.lower()).strip()
    if any(hook_norm.startswith(x) for x in generic):
        warnings.append("Accroche générique : commencer par une tension, un chiffre contextualisé ou une question précise.")
    if len(hook_words) < 7 or len(hook_words) > 28:
        warnings.append("Accroche trop courte ou trop longue : viser 7 à 20 mots parlés.")
    if len(title) > 70:
        warnings.append("Titre trop long : viser 45 à 70 caractères.")
    if video_format == "short" and not 90 <= len(all_words) <= 140:
        warnings.append("Short hors cible éditoriale : viser environ 110 à 125 mots, sans remplissage.")
    fourgrams = Counter(
        tuple(w.lower() for w in all_words[i:i+4])
        for i in range(max(0, len(all_words)-3))
    )
    repeated = [" ".join(k) for k, v in fourgrams.items() if v >= 3]
    if repeated:
        warnings.append("Répétition détectée : reformuler les expressions récurrentes (" + "; ".join(repeated[:3]) + ").")
    long_sentences = sum(1 for sentence in sentences if len(words(sentence)) > 32)
    if long_sentences:
        warnings.append(f"{long_sentences} phrase(s) dépassent 32 mots : simplifier pour la narration.")
    unique_ratio = len(set(w.lower() for w in all_words)) / max(1, len(all_words))
    if unique_ratio < 0.42:
        warnings.append("Vocabulaire très répétitif : varier les formulations et les exemples.")
    score = max(0, 100 - 18*sum("Accroche générique" in x for x in warnings)
                - 8*sum("Accroche trop" in x for x in warnings)
                - 8*sum("Répétition détectée" in x for x in warnings)
                - 5*long_sentences - 10*sum("Vocabulaire très" in x for x in warnings)
                - 10*sum("hors cible" in x for x in warnings))
    return {
        "score": score, "status": "review" if warnings else "pass",
        "word_count": len(all_words), "hook_word_count": len(hook_words),
        "sentence_count": len(sentences), "long_sentences": long_sentences,
        "unique_word_ratio": round(unique_ratio, 3), "warnings": warnings,
        "note": "Contrôle éditorial interne, pas une prédiction des recommandations YouTube."
    }


def srt_seconds(value):
    h, m, rest = value.split(":")
    sec, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000


def validate_srt(path, duration, expected_text):
    raw = path.read_text(encoding="utf-8").strip()
    blocks = re.split(r"\n\s*\n", raw)
    previous_end, count = -1.0, 0
    for block in blocks:
        lines = block.splitlines()
        if len(lines) < 3 or "-->" not in lines[1]:
            raise SystemExit("Sous-titres: bloc SRT mal formé.")
        start_text, end_text = [x.strip() for x in lines[1].split("-->")]
        start, end = srt_seconds(start_text), srt_seconds(end_text)
        if end <= start or start < previous_end - 0.02 or end > duration + 0.5:
            raise SystemExit("Sous-titres: horodatage invalide, chevauchement ou dépassement vidéo.")
        if end - start < 0.06:
            raise SystemExit(f"Sous-titres: mot affiché trop brièvement ({end-start:.2f}s).")
        caption_words = " ".join(lines[2:]).split()
        if not 1 <= len(caption_words) <= 3:
            raise SystemExit("Sous-titres: chaque apparition doit contenir de un à trois mots.")
        previous_end, count = end, count + 1
    if count < 5:
        raise SystemExit("Sous-titres: trop peu de segments.")
    caption_text = " ".join(" ".join(block.splitlines()[2:]) for block in blocks)
    expected_tokens = [x.lower() for x in words(expected_text)]
    caption_tokens = [x.lower() for x in words(caption_text)]
    if caption_tokens != expected_tokens:
        limit = min(len(caption_tokens), len(expected_tokens))
        mismatch = next((i for i in range(limit) if caption_tokens[i] != expected_tokens[i]), limit)
        raise SystemExit(
            "Sous-titres: transcription différente de la narration "
            f"(première divergence au mot {mismatch + 1}; "
            f"{len(caption_tokens)} mots affichés / {len(expected_tokens)} attendus)."
        )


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
    print(f"Vidéo {idx}: audio mesuré à {lufs:.1f} LUFS", flush=True)


def render_one(pair):
    idx, item = pair
    title = str(item.get("title", "")).strip()
    hook = str(item.get("hook", "")).strip()
    script = str(item.get("script", "")).strip()
    cta = str(item.get("cta", "Abonne-toi pour comprendre.")).strip()
    style = str(item.get("style", "explainer-2d")).strip()
    if style != "explainer-2d":
        raise SystemExit(
            f"Vidéo {idx}: style « {style} » refusé. Wealth Factory utilise exclusivement "
            "la direction artistique canonique explainer-2d."
        )
    video_format = str(item.get("format", "short")).strip().lower()
    character_style = str(item.get("character_style", "student-hustler")).strip().lower()
    if video_format != "short" or character_style != "student-hustler":
        raise SystemExit(f"Vidéo {idx}: seul le Short portrait Student Hustler est activé.")
    if not title or not hook or not cta or len(words(hook + " " + script + " " + cta)) < 30:
        raise SystemExit(f"Vidéo {idx}: titre, hook, CTA et au moins 30 mots requis.")
    if style != "explainer-2d":
        raise SystemExit(f"Vidéo {idx}: seul le style canonique Wealth Factory « explainer-2d » est autorisé.")

    isolated_out = DEST / f"_work-video-{idx:02d}"
    target = DEST / f"video-{idx:02d}"
    shutil.rmtree(isolated_out, ignore_errors=True)
    shutil.rmtree(target, ignore_errors=True)
    isolated_out.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update({
        "VIDEO_TITLE": title, "VIDEO_HOOK": hook, "VIDEO_SCRIPT": script,
        "VIDEO_CTA": cta, "VIDEO_STYLE": style,
        "VIDEO_AUDIENCE": str(item.get("audience", "")),
        "VIDEO_SERIES": str(item.get("series", "")),
        "CLIPO_VIDEO_FORMAT": video_format,
        "CLIPO_CHARACTER_STYLE": character_style,
        "CLIPO_OUTPUT_DIR": str(isolated_out),
        "CLIPO_MUSIC_BED": str(MUSIC_BED),
    })
    print(f"\n=== CLIPO {idx}/{len(BATCH)}: {title} ===", flush=True)
    rendered = subprocess.run(
        [sys.executable, str(ROOT / "render.py")], cwd=ROOT, env=env,
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
    )
    if rendered.returncode != 0:
        tail = "\n".join(rendered.stdout.splitlines()[-35:])
        print(f"\nDIAGNOSTIC VIDÉO {idx}:\n{tail}", flush=True)
        raise RuntimeError(
            f"renderer exit {rendered.returncode}; diagnostic: " +
            " | ".join(rendered.stdout.splitlines()[-8:])
        )
    print(rendered.stdout, end="", flush=True)

    target.mkdir(parents=True, exist_ok=True)
    for name in ("clipo-video.mp4", "thumbnail.jpg", "subtitles.srt", "metadata.json", "credits.txt"):
        source = isolated_out / name
        if not source.exists() or source.stat().st_size == 0:
            raise SystemExit(f"Vidéo {idx}: fichier manquant {name}.")
        shutil.copy2(source, target / name)

    meta = json.loads((target / "metadata.json").read_text(encoding="utf-8"))
    quality = editorial_quality(title, hook, script, cta, video_format)
    meta["editorial_quality"] = quality
    sources = item.get("sources", [])
    if sources:
        if not isinstance(sources, list) or any(not isinstance(source, dict) or not str(source.get("url", "")).startswith("https://") for source in sources):
            raise SystemExit(f"Vidéo {idx}: sources factuelles invalides; chaque source doit fournir une URL HTTPS.")
        meta["sources"] = sources
    description = str(item.get("description", "")).strip()
    if description:
        meta["description"] = description
    if item.get("fact_check_date"):
        meta["fact_check_date"] = str(item["fact_check_date"])
    (target / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Contrôle éditorial : {quality['score']}/100 — {quality['status']}", flush=True)
    for warning in quality["warnings"]:
        print(f"À corriger : {warning}", flush=True)
    if int(meta.get("word_count", 0)) < 30:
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
    if not video or (video.get("width"), video.get("height")) != (1080, 1920) or video.get("r_frame_rate") != "30/1":
        raise SystemExit(f"Vidéo {idx}: le moteur Shorts doit produire du 1080x1920 à 30 i/s.")
    if not audio or audio.get("sample_rate") != "48000" or not 20 <= duration <= 75:
        raise SystemExit(f"Vidéo {idx}: audio ou durée incorrects ({duration:.1f}s; attendu 20–75s).")
    validate_srt(target / "subtitles.srt", duration, hook + " " + script + " " + cta)
    with Image.open(target / "thumbnail.jpg") as thumb:
        if thumb.size != (1280, 720):
            raise SystemExit(f"Vidéo {idx}: miniature invalide ({thumb.size}); attendu 1280x720.")
    validate_loudness(target / "clipo-video.mp4", idx)
    print(f"VALIDÉE: {title} ({duration:.1f} s)", flush=True)
    shutil.rmtree(isolated_out, ignore_errors=True)
    return {"index": idx, "title": title, "folder": target.name, **meta}


def main():
    global BATCH
    BATCH = load_batch(os.environ.get("BATCH_JSON"))
    DEST.mkdir(exist_ok=True)
    CACHE.mkdir(exist_ok=True)
    if not MUSIC_BED.is_file() or MUSIC_BED.stat().st_size == 0:
        sys.path.insert(0, str(ROOT))
        from render import write_music_bed
        write_music_bed(MUSIC_BED, 620.0)
    results, failures = [], []
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {pool.submit(render_one, (idx, item)): (idx, item) for idx, item in enumerate(BATCH, 1)}
        for future in concurrent.futures.as_completed(futures):
            idx, item = futures[future]
            try:
                results.append(future.result())
            except BaseException as exc:
                message = f"{type(exc).__name__}: {exc}"
                failures.append({"index": idx, "title": str(item.get("title", "")), "error": message})
                print(f"\nÉCHEC VIDÉO {idx}: {message}", flush=True)
    results.sort(key=lambda x: x["index"])
    failures.sort(key=lambda x: x["index"])
    (DEST / "index.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    (DEST / "failures.json").write_text(json.dumps(failures, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nLOT TERMINÉ: {len(results)}/{len(BATCH)} vidéo(s) validée(s), {len(failures)} échec(s).", flush=True)
    if failures or len(results) != len(BATCH):
        raise SystemExit(
            f"Lot refusé : {len(failures)} échec(s), {len(results)}/{len(BATCH)} réussite(s). "
            "Aucune Release ne doit être créée pour un lot partiel."
        )


if __name__ == "__main__":
    main()
