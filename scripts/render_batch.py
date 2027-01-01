#!/usr/bin/env python3
"""Render and validate up to five Clipo videos sequentially to protect CPU/RAM limits."""
import concurrent.futures
import json, os, re, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "batch-output"
CACHE = ROOT / ".cache"
MUSIC_BED = CACHE / "clipo-music-bed-140s.wav"
MAX_BATCH = 5
MAX_WORKERS = 1  # One full-resolution renderer at a time; avoids CPU contention on standard runners.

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
    print(f"Vidéo {idx}: audio mesuré à {lufs:.1f} LUFS", flush=True)

def render_input_matches_brief(item, expected):
    """Require the rendered title, narration and CTA to equal the approved brief."""
    return all(
        item.get(field, "explainer-2d" if field == "style" else None) == expected[field]
        for field in ("title", "hook", "script", "cta", "style")
    )

def validate_policy_briefs(items):
    """Validate every brief and bind every render field to that exact brief."""
    for idx, item in enumerate(items, 1):
        if not isinstance(item, dict):
            raise SystemExit(f"Élément {idx}: objet attendu.")
        raw_path = item.get("brief_path")
        if not isinstance(raw_path, str) or not raw_path.strip():
            raise SystemExit(f"Vidéo {idx}: brief_path obligatoire; aucun rendu sans contrôle éditorial.")
        brief_path = (ROOT / raw_path).resolve()
        if ROOT not in brief_path.parents or not brief_path.is_file():
            raise SystemExit(f"Vidéo {idx}: brief_path doit désigner un fichier existant dans le dépôt.")
        prep_root = ROOT / "work" / "batch-policy" / f"video-{idx:02d}"
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "prepare_approved_episode.py"),
             "--brief", str(brief_path), "--output", str(prep_root)],
            cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
        )
        print(f"\\n=== APPROVED BRIEF VIDÉO {idx} ===\\n{result.stdout}", flush=True)
        if result.returncode != 0:
            raise SystemExit(f"Vidéo {idx}: brief bloqué; aucun rendu du lot n'est autorisé.")
        brief = json.loads(brief_path.read_text(encoding="utf-8"))
        expected_path = prep_root / brief["episode_id"] / "render-input.json"
        expected = json.loads(expected_path.read_text(encoding="utf-8"))
        if not render_input_matches_brief(item, expected):
            raise SystemExit(
                f"Vidéo {idx}: les champs de rendu ne correspondent pas exactement au brief approuvé; lot bloqué."
            )

def render_one(pair):
    idx, item = pair
    if not isinstance(item, dict):
        raise SystemExit(f"Élément {idx}: objet attendu.")
    title = str(item.get("title", "")).strip()
    hook = str(item.get("hook", "")).strip()
    script = str(item.get("script", "")).strip()
    cta = str(item.get("cta", "Abonne-toi pour comprendre.")).strip()
    style = str(item.get("style", "explainer-2d")).strip()
    if not title or not hook or not cta or len(words(hook + " " + script + " " + cta)) < 30:
        raise SystemExit(f"Vidéo {idx}: titre, hook, CTA et au moins 30 mots requis.")
    if style not in ("explainer-2d", "navy-gold", "editorial", "terminal"):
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
    for name in ("clipo-video.mp4", "subtitles.srt", "metadata.json", "credits.txt"):
        source = isolated_out / name
        if not source.exists() or source.stat().st_size == 0:
            raise SystemExit(f"Vidéo {idx}: fichier manquant {name}.")
        shutil.copy2(source, target / name)

    # Detailed frame-sampled comparison against the committed Wealth Factory reference profile.
    qa_env = os.environ.copy()
    qa_env.update({
        "CLIPO_QA_VIDEO": str(target / "clipo-video.mp4"),
        "CLIPO_QA_SRT": str(target / "subtitles.srt"),
        "CLIPO_QA_META": str(target / "metadata.json"),
        "CLIPO_QA_REPORT": str(target / "verification-report.json"),
        "CLIPO_QA_PROFILE": str(ROOT / "quality" / "wealth-factory-reference.json"),
    })
    qa = subprocess.run([sys.executable, str(ROOT / "scripts" / "verify_video.py")],
                        cwd=ROOT, env=qa_env, text=True, stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT)
    print(qa.stdout, flush=True)
    if qa.returncode != 0:
        raise SystemExit(f"Vidéo {idx}: contrôle détaillé Wealth Factory refusé; rapport: {target / 'verification-report.json'}")

    meta = json.loads((target / "metadata.json").read_text(encoding="utf-8"))
    qa_report = json.loads((target / "verification-report.json").read_text(encoding="utf-8"))
    meta["quality_score"] = qa_report["score"]
    meta["quality_status"] = qa_report["status"]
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
    if not video or video.get("width") != 1080 or video.get("height") != 1920 or video.get("r_frame_rate") != "30/1":
        raise SystemExit(f"Vidéo {idx}: format vidéo incorrect.")
    if not audio or audio.get("sample_rate") != "48000" or not 20 <= duration <= 75:
        raise SystemExit(f"Vidéo {idx}: audio ou durée incorrects.")
    validate_srt(target / "subtitles.srt", duration)
    validate_loudness(target / "clipo-video.mp4", idx)
    print(f"VALIDÉE: {title} ({duration:.1f} s)", flush=True)
    shutil.rmtree(isolated_out, ignore_errors=True)
    return {"index": idx, "title": title, "folder": target.name, **meta}

def main():
    global BATCH
    raw_batch = os.environ.get("BATCH_JSON", "").strip()
    if not raw_batch:
        raise SystemExit("BATCH_JSON est obligatoire : aucun lot implicite ne sera lancé.")
    try:
        BATCH = json.loads(raw_batch)
    except Exception as exc:
        raise SystemExit(f"BATCH_JSON invalide: {exc}")
    if not isinstance(BATCH, list) or not 1 <= len(BATCH) <= MAX_BATCH:
        raise SystemExit(f"Le lot doit contenir entre 1 et {MAX_BATCH} vidéos.")
    # Validate all reviewed briefs before starting any render.
    validate_policy_briefs(BATCH)
    DEST.mkdir(exist_ok=True)
    CACHE.mkdir(exist_ok=True)
    # One deterministic 140-second music bed is shared by all parallel renders.
    # This avoids generating the same PCM waveform independently in each worker.
    if not MUSIC_BED.is_file() or MUSIC_BED.stat().st_size == 0:
        sys.path.insert(0, str(ROOT))
        from render import write_music_bed
        write_music_bed(MUSIC_BED, 140.0)
    results = []
    failures = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {pool.submit(render_one, (idx, item)): (idx, item) for idx, item in enumerate(BATCH, 1)}
        for future in concurrent.futures.as_completed(futures):
            idx, item = futures[future]
            try:
                results.append(future.result())
            except Exception as exc:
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
