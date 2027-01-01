#!/usr/bin/env python3
"""Convert a Clipo Studio export into a validated renderer environment."""
import argparse
import json
import re
import uuid
from pathlib import Path

VOICE_DIRECTIONS = {"documentary", "pedagogical", "dynamic", "neutral"}
VISUAL_STYLES = {
    "Motion design éditorial": "editorial",
    "Illustration 2D": "explainer-2d",
    "Documentaire / archives": "navy-gold",
    "Storytelling animé": "explainer-2d",
    "Minimaliste typographique": "terminal",
}


def clean(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def load_export(path):
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or payload.get("clipoExportVersion") != 1:
        raise ValueError("Fichier refusé : export Clipo Studio version 1 attendu.")
    if payload.get("format") != "short":
        raise ValueError("Le moteur Clipo actuel accepte uniquement les briefs Short 9:16. Le long format reste séparé.")
    title = clean(payload.get("title"))
    brand_name = clean(payload.get("brandName") or "CLIPO")
    if not brand_name or len(brand_name) > 48:
        raise ValueError("Le nom de marque doit contenir entre 1 et 48 caractères.")
    hook = clean(payload.get("hook"))
    cta = clean(payload.get("cta"))
    voice = clean(payload.get("voice") or "documentary").lower()
    style_label = clean(payload.get("visual") or "Motion design éditorial")
    style = VISUAL_STYLES.get(style_label)
    scenes = payload.get("scenes")
    if not title or not hook or not cta:
        raise ValueError("Le titre, l'accroche et l'appel à l'action sont obligatoires.")
    if voice not in VOICE_DIRECTIONS:
        raise ValueError("Direction vocale non prise en charge : " + voice)
    if not style:
        raise ValueError("Direction visuelle non prise en charge : " + style_label)
    if not isinstance(scenes, list) or not scenes or len(scenes) > 80:
        raise ValueError("Le brief doit contenir entre 1 et 80 scènes.")
    normalized = []
    for index, scene in enumerate(scenes, 1):
        if not isinstance(scene, dict):
            raise ValueError(f"Scène {index} invalide.")
        text = clean(scene.get("text"))
        visual = clean(scene.get("visualPrompt"))
        transition = clean(scene.get("transition") or "cut").lower()
        duration = scene.get("duration")
        if not text or len(text) > 4000:
            raise ValueError(f"Scène {index} : narration manquante ou trop longue.")
        if len(visual) > 1000:
            raise ValueError(f"Scène {index} : intention visuelle trop longue.")
        if transition not in {"cut", "fade", "dissolve", "slide"}:
            raise ValueError(f"Scène {index} : transition non prise en charge.")
        if duration is not None and (isinstance(duration, bool) or not isinstance(duration, (int, float)) or not 1 <= float(duration) <= 180):
            raise ValueError(f"Scène {index} : durée cible hors limites (1–180 s).")
        normalized.append({
            "text": text,
            "visualPrompt": visual,
            "duration": float(duration) if duration is not None else None,
            "transition": transition,
        })
    script = "\n\n".join(scene["text"] for scene in normalized)
    words = re.findall(r"\b[\wÀ-ÿ'-]+\b", hook + " " + script + " " + cta)
    if len(words) < 30:
        raise ValueError("Le script est trop court : 30 mots minimum, accroche et CTA inclus.")
    if len(words) > 1200:
        raise ValueError("Le script dépasse 1 200 mots : découpe-le en plusieurs vidéos.")
    subtitles = payload.get("subtitles") or ""
    if not isinstance(subtitles, str) or len(subtitles) > 500000:
        raise ValueError("Le fichier de sous-titres doit être du texte de 500 Ko maximum.")
    mix = payload.get("audioMix") or {}
    try:
        gain_percent = float(mix.get("musicGain", 12))
    except (TypeError, ValueError):
        raise ValueError("Le niveau musical doit être numérique.")
    if not 0 <= gain_percent <= 35:
        raise ValueError("Le niveau musical doit rester entre 0 et 35 %.")
    return {
        "title": title,
        "brand_name": brand_name,
        "hook": hook,
        "cta": cta,
        "voice": voice,
        "style": style,
        "script": script,
        "scenes": normalized,
        "music_gain": round(min(0.08, (gain_percent / 100.0) * 0.15), 4),
        "music_asset": payload.get("musicAsset"),
        "subtitles": subtitles,
        "word_count": len(words),
    }


def write_github_env(values, env_path):
    with Path(env_path).open("a", encoding="utf-8") as output:
        for key, value in values.items():
            text = str(value)
            if "\n" in text or "\r" in text:
                marker = "CLIPO_" + uuid.uuid4().hex
                output.write(f"{key}<<{marker}\n{text}\n{marker}\n")
            else:
                output.write(f"{key}={text}\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--brief", required=True)
    parser.add_argument("--scene-plan", required=True)
    parser.add_argument("--env", required=True)
    parser.add_argument("--music-path", default="")
    args = parser.parse_args()
    payload = load_export(args.brief)
    music_path = args.music_path.strip()
    if payload["music_asset"] and not music_path:
        raise ValueError("Une musique est sélectionnée dans Studio. Ajoute le fichier audio au dépôt et fournis --music-path pour conserver ce choix.")
    if music_path and not Path(music_path).is_file():
        raise ValueError("Fichier musical introuvable : " + music_path)
    scene_path = Path(args.scene_plan)
    scene_path.parent.mkdir(parents=True, exist_ok=True)
    scene_path.write_text(json.dumps(payload["scenes"], ensure_ascii=False, indent=2), encoding="utf-8")
    values = {
        "VIDEO_TITLE": payload["title"],
        "CLIPO_BRAND_NAME": payload["brand_name"],
        "CLIPO_USE_WEALTH_FACTORY_MASCOT": "1" if payload["brand_name"].casefold() == "wealth factory" else "0",
        "CLIPO_GENERIC_VISUALS": "0" if payload["brand_name"].casefold() == "wealth factory" else "1",
        "VIDEO_HOOK": payload["hook"],
        "VIDEO_SCRIPT": payload["script"],
        "VIDEO_CTA": payload["cta"],
        "VIDEO_STYLE": payload["style"],
        "CLIPO_VOICE_DIRECTION": payload["voice"],
        "CLIPO_SCENE_PLAN_PATH": str(scene_path),
        "CLIPO_MUSIC_GAIN": payload["music_gain"],
    }
    if music_path:
        values["CLIPO_MUSIC_BED"] = music_path
    if payload["subtitles"].strip():
        subtitle_path = scene_path.with_name("clipo-subtitles.srt")
        subtitle_path.write_text(payload["subtitles"], encoding="utf-8")
        values["CLIPO_SUBTITLE_OVERRIDE_PATH"] = str(subtitle_path)
    write_github_env(values, args.env)
    print(json.dumps({
        "title": payload["title"],
        "brand_name": payload["brand_name"],
        "voice": payload["voice"],
        "visual_style": payload["style"],
        "scene_count": len(payload["scenes"]),
        "word_count": payload["word_count"],
        "music_gain": payload["music_gain"],
        "music_asset": bool(payload["music_asset"]),
        "scene_plan": str(scene_path),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
