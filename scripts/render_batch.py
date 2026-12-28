#!/usr/bin/env python3
"""Render and validate up to five Clipo videos, three concurrently."""
import concurrent.futures
from collections import Counter
import json, os, re, shutil, subprocess, sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "batch-output"
CACHE = ROOT / ".cache"
MUSIC_BED = CACHE / "clipo-music-bed-v3-620s.wav"
MAX_BATCH = 5
MAX_WORKERS = 1  # Un seul rendu à la fois pour limiter la charge du runner.

def words(text):
    return re.findall(r"\b[\wÀ-ÿ'-]+\b", text or "")


def editorial_quality(title, hook, script, cta, video_format):
    """Deterministic editorial checks; advisory only, never a proxy for YouTube ranking."""
    all_words = words(" ".join((hook, script, cta)))
    hook_words = words(hook)
    sentences = [x.strip() for x in re.split(r"(?<=[.!?])\\s+", script) if x.strip()]
    normalized = [re.sub(r"[^a-z0-9à-ÿ]+", " ", x.lower()).strip() for x in sentences]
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
    if video_format == "long-form" and not 600 <= len(all_words) <= 1400:
        warnings.append("Vidéo longue hors cible : viser 600 à 1 400 mots.")
    fourgrams = Counter(
        tuple(w.lower() for w in all_words[i:i+4])
        for i in range(max(0, len(all_words)-3))
    )
    repeated = [ " ".join(k) for k,v in fourgrams.items() if v >= 3 ]
    if repeated:
        warnings.append("Répétition détectée : reformuler les expressions récurrentes (" + "; ".join(repeated[:3]) + ").")
    long_sentences = sum(1 for s in sentences if len(words(s)) > 32)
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
        "score": score,
        "status": "review" if warnings else "pass",
        "word_count": len(all_words),
        "hook_word_count": len(hook_words),
        "sentence_count": len(sentences),
        "long_sentences": long_sentences,
        "unique_word_ratio": round(unique_ratio, 3),
        "warnings": warnings,
        "note": "Contrôle éditorial interne, pas une prédiction des recommandations YouTube."
    }

def srt_seconds(value):
    h, m, rest = value.split(":")
    sec, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000

def validate_srt(path, duration, expected_text):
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
        if end - start < 0.06:
            raise SystemExit(f"Sous-titres: mot affiché trop brièvement ({end-start:.2f}s).")
        if len(" ".join(lines[2:]).split()) != 1:
            raise SystemExit("Sous-titres: chaque apparition doit contenir exactement un mot.")
        previous_end = end
        count += 1
    if count < 5:
        raise SystemExit("Sous-titres: trop peu de segments.")
    # Compare every caption token against the exact narration brief. This catches
    # dropped words, truncated captions and accidental subtitle/text drift.
    caption_text = " ".join(
        " ".join(block.splitlines()[2:])
        for block in blocks
    )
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
    if not isinstance(item, dict):
        raise SystemExit(f"Élément {idx}: objet attendu.")
    title = str(item.get("title", "")).strip()
    hook = str(item.get("hook", "")).strip()
    script = str(item.get("script", "")).strip()
    cta = str(item.get("cta", "Abonne-toi pour comprendre.")).strip()
    style = str(item.get("style", "explainer-2d")).strip()
    video_format = str(item.get("format", "short")).strip().lower()
    long_form = video_format == "long-form"
    character_style = str(item.get("character_style", "storybook" if long_form else "student-hustler")).strip().lower()
    if video_format not in ("short", "long-form"):
        raise SystemExit(f"Vidéo {idx}: format attendu: short ou long-form.")
    if character_style not in ("storybook", "student-hustler"):
        raise SystemExit(f"Vidéo {idx}: personnage non autorisé.")
    if long_form and character_style != "storybook":
        raise SystemExit(f"Vidéo {idx}: le format long utilise le personnage storybook Pip.")
    if not title or not hook or not cta or len(words(hook + " " + script + " " + cta)) < 30:
        raise SystemExit(f"Vidéo {idx}: titre, hook, CTA et au moins 30 mots requis.")
    if style not in ("explainer-2d", "navy-gold", "editorial", "terminal", "cinematic"):
        raise SystemExit(f"Vidéo {idx}: style non autorisé.")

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
        tail = "\\n".join(rendered.stdout.splitlines()[-35:])
        print(f"\nDIAGNOSTIC VIDÉO {idx}:\\n{tail}", flush=True)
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

    # Convert the long-form master to native 16:9 and rebuild its landscape thumbnail.
    if long_form:
        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "format_long_form.py"),
             str(target / "clipo-video.mp4"), str(target / "metadata.json"),
             str(target / "thumbnail.jpg")],
            cwd=ROOT, env=env, check=True
        )

    meta = json.loads((target / "metadata.json").read_text(encoding="utf-8"))
    quality = editorial_quality(title, hook, script, cta, video_format)
    meta["editorial_quality"] = quality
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
    expected_dimensions = (1920, 1080) if long_form else (1080, 1920)
    if not video or (video.get("width"), video.get("height")) != expected_dimensions or video.get("r_frame_rate") != "30/1":
        raise SystemExit(
            f"Vidéo {idx}: format vidéo incorrect; attendu "
            f"{expected_dimensions[0]}x{expected_dimensions[1]}."
        )
    min_duration, max_duration = (300, 600) if long_form else (20, 75)
    if not audio or audio.get("sample_rate") != "48000" or not min_duration <= duration <= max_duration:
        raise SystemExit(f"Vidéo {idx}: audio ou durée incorrects ({duration:.1f}s; attendu {min_duration}–{max_duration}s).")
    validate_srt(target / "subtitles.srt", duration, hook + " " + script + " " + cta)
    with Image.open(target / "thumbnail.jpg") as thumb:
        if thumb.size != (1280, 720):
            raise SystemExit(f"Vidéo {idx}: miniature invalide ({thumb.size}); attendu 1280x720.")
    # French-first production: euro-denominated amounts are valid when relevant to the narration.
    validate_loudness(target / "clipo-video.mp4", idx)
    print(f"VALIDÉE: {title} ({duration:.1f} s)", flush=True)
    shutil.rmtree(isolated_out, ignore_errors=True)
    return {"index": idx, "title": title, "folder": target.name, **meta}

def main():
    global BATCH
    try:
        BATCH = json.loads(os.environ["BATCH_JSON"])
    except Exception as exc:
        raise SystemExit(f"BATCH_JSON invalide: {exc}")
    if not isinstance(BATCH, list) or not 1 <= len(BATCH) <= MAX_BATCH:
        raise SystemExit(f"Le lot doit contenir entre 1 et {MAX_BATCH} vidéos.")
    if any(isinstance(item, dict) and item.get("format") == "long-form" for item in BATCH) and len(BATCH) > 1:
        raise SystemExit("Les vidéos longues doivent être rendues seules pour respecter le budget CPU du runner.")
    DEST.mkdir(exist_ok=True)
    CACHE.mkdir(exist_ok=True)
    # One deterministic 140-second music bed is shared by all parallel renders.
    # This avoids generating the same PCM waveform independently in each worker.
    if not MUSIC_BED.is_file() or MUSIC_BED.stat().st_size == 0:
        sys.path.insert(0, str(ROOT))
        from render import write_music_bed
        write_music_bed(MUSIC_BED, 620.0)
    results = []
    failures = []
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
    if not results:
        raise SystemExit("Aucune vidéo validée : lot refusé.")

if __name__ == "__main__":
    main()
