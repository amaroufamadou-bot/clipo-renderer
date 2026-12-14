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
        style = str(item.get("style", "navy-gold")).strip()
        if not title or not hook or not cta or len(words(hook + " " + script + " " + cta)) < 110:
            raise SystemExit(f"Vidéo {idx}: titre, hook, CTA et au moins 110 mots requis.")
        if style not in ("navy-gold", "editorial", "terminal"):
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
        for name in ("clipo-video.mp4", "subtitles.srt", "metadata.json"):
            source = OUT / name
            if not source.exists() or source.stat().st_size == 0:
                raise SystemExit(f"Vidéo {idx}: fichier manquant {name}.")
            shutil.copy2(source, target / name)
        meta = json.loads((target / "metadata.json").read_text(encoding="utf-8"))
        results.append({"index": idx, "title": title, "folder": target.name, **meta})
        print(f"VALIDÉ: {target / 'clipo-video.mp4'} ({meta.get('duration_seconds')} s)", flush=True)
    (DEST / "index.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nLOT TERMINÉ: {len(results)} vidéo(s).", flush=True)

if __name__ == "__main__":
    main()
