#!/usr/bin/env python3
"""Editorial preflight for Wealth Factory. A local production gate, not a YouTube score."""
from __future__ import annotations

import re
from collections import Counter

WORD_RE = re.compile(r"\b[\wÀ-ÿ'-]+\b", re.UNICODE)
URL_RE = re.compile(r"https?://[^\s<>()]+", re.IGNORECASE)
GENERIC_OPENERS = (
    "bonjour tout le monde", "salut tout le monde",
    "aujourd'hui nous allons", "dans cette vidéo nous allons",
    "bienvenue sur cette chaîne",
)
RISKY_PROMISES = (
    "rendement garanti", "profit garanti", "sans aucun risque",
    "sans risque", "deviens riche rapidement", "argent facile garanti",
    "gains assurés", "100 % sûr", "100% sûr",
)


def words(text: str) -> list[str]:
    return WORD_RE.findall(text or "")


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text or "") if s.strip()]


def evaluate(item: dict) -> dict:
    title = str(item.get("title", "")).strip()
    hook = str(item.get("hook", "")).strip()
    script = str(item.get("script", "")).strip()
    cta = str(item.get("cta", "")).strip()
    video_format = str(item.get("format", "short")).strip().lower()
    sources_value = item.get("sources", [])
    if isinstance(sources_value, str):
        sources = [x.strip() for x in sources_value.splitlines() if x.strip()]
    elif isinstance(sources_value, list):
        sources = [str(x).strip() for x in sources_value if str(x).strip()]
    else:
        sources = []
    research_notes = str(item.get("research_notes", "")).strip()
    originality_angle = str(item.get("originality_angle", "")).strip()
    sources_verified = item.get("sources_verified") is True

    blockers: list[str] = []
    warnings: list[str] = []
    minimum_sources = 2 if video_format == "long-form" else 1
    urls = []
    for source in sources:
        match = URL_RE.search(source)
        if not match:
            blockers.append(f"Source invalide (URL HTTPS/HTTP attendue) : {source[:100]}")
        else:
            urls.append(match.group(0).rstrip(".,;"))
    if len(set(urls)) < minimum_sources:
        blockers.append(f"Au moins {minimum_sources} source(s) distincte(s) sont requises pour ce format.")
    if not sources_verified:
        blockers.append("Les sources doivent être déclarées vérifiées par un humain avant le rendu.")
    if len(research_notes) < 40:
        blockers.append("Ajouter des notes de recherche précisant les faits, chiffres et limites vérifiés (40 caractères minimum).")
    if len(originality_angle) < 40:
        blockers.append("Décrire la valeur originale de cette vidéo (angle, analyse ou exemple propre ; 40 caractères minimum).")
    if not title or not hook or not script or not cta:
        blockers.append("Titre, accroche, narration et CTA sont obligatoires.")

    all_words = words(" ".join((hook, script, cta)))
    hook_words = words(hook)
    sentences = _sentences(script)
    normalized = [re.sub(r"[^a-z0-9à-ÿ]+", " ", s.lower()).strip() for s in sentences]
    duplicate_sentences = [s for s, n in Counter(normalized).items() if s and n > 1]
    if duplicate_sentences:
        warnings.append("Une ou plusieurs phrases sont répétées à l'identique dans le script.")
    hook_norm = re.sub(r"[^a-z0-9à-ÿ]+", " ", hook.lower()).strip()
    if any(hook_norm.startswith(x) for x in GENERIC_OPENERS):
        warnings.append("Accroche générique : ouvrir sur un problème, une question précise ou un fait contextualisé.")
    if not 7 <= len(hook_words) <= 22:
        warnings.append("Accroche : viser 7 à 22 mots parlés, avec une promesse précise et tenue par la vidéo.")
    if len(title) > 70:
        warnings.append("Titre trop long : viser 45 à 70 caractères et une promesse immédiatement compréhensible.")
    if len(title) < 28:
        warnings.append("Titre trop court ou trop vague : préciser le sujet et le bénéfice réel.")
    if video_format == "long-form" and not 600 <= len(all_words) <= 1400:
        warnings.append("Vidéo longue : viser 600 à 1 400 mots au total.")
    if video_format == "short" and not 90 <= len(all_words) <= 140:
        warnings.append("Short : viser environ 90 à 140 mots, sans remplissage.")
    long_sentences = sum(1 for s in sentences if len(words(s)) > 32)
    if long_sentences:
        warnings.append(f"{long_sentences} phrase(s) dépassent 32 mots : simplifier pour la narration.")
    unique_ratio = len(set(w.lower() for w in all_words)) / max(1, len(all_words))
    if unique_ratio < 0.42:
        warnings.append("Vocabulaire très répétitif : varier les formulations et les exemples.")
    fourgrams = Counter(tuple(w.lower() for w in all_words[i:i+4]) for i in range(max(0, len(all_words)-3)))
    repeated = [" ".join(k) for k, n in fourgrams.items() if n >= 3]
    if repeated:
        warnings.append("Expressions répétées : reformuler " + "; ".join(repeated[:3]) + ".")
    if not re.search(r"\b(exemple|imaginons|supposons|cas concret|par exemple|prenons)\b", script, re.I):
        warnings.append("Ajouter au moins un cas concret ou un exemple chiffré expliqué.")
    if not re.search(r"\b(limite|risque|attention|dépend|peut varier|incertitude|pas garanti|ne garantit)\b", script, re.I):
        warnings.append("Ajouter une nuance sur les limites, les risques ou les situations où le conseil ne s'applique pas.")
    if any(term in (hook + " " + script).lower() for term in RISKY_PROMISES):
        warnings.append("Promesse financière absolue détectée : vérifier le contexte et supprimer toute garantie trompeuse.")
    if not urls:
        warnings.append("Aucune source exploitable n'est jointe au dossier éditorial.")

    score = max(0, 100 - 12 * len(blockers) - 6 * len(warnings))
    status = "blocked" if blockers else ("review" if warnings else "pass")
    return {
        "status": status,
        "score": score,
        "word_count": len(all_words),
        "hook_word_count": len(hook_words),
        "sentence_count": len(sentences),
        "long_sentences": long_sentences,
        "unique_word_ratio": round(unique_ratio, 3),
        "sources": urls,
        "sources_verified": sources_verified,
        "research_notes": research_notes,
        "originality_angle": originality_angle,
        "blockers": blockers,
        "warnings": warnings,
        "note": "Contrôle éditorial interne : ce score n'est ni un score YouTube ni une garantie de monétisation."
    }


def main() -> int:
    import argparse
    import json
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="JSON file containing one video brief")
    args = parser.parse_args()
    with open(args.input, encoding="utf-8") as f:
        item = json.load(f)
    result = evaluate(item)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result["status"] == "blocked" else 0


if __name__ == "__main__":
    raise SystemExit(main())
