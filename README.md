# Wealth Factory FR — moteur vidéo

Moteur open source de production de vidéos courtes de finance en **français**. Le rendu est exécuté dans GitHub Actions avec Python, FFmpeg et Kokoro-82M ONNX. Aucun service de génération payant ni clé API n'est nécessaire.

## Production

- Format vertical : 1080 × 1920, 30 i/s, MP4 H.264 + AAC 48 kHz.
- Narration française : voix Kokoro `ff_siwis`, vitesse réglable.
- Direction artistique : animation explicative 2D/2.5D, bleu nuit, blanc et orange Wealth Factory.
- Mascotte : Student Hustler officiel uniquement, sans redessin ni personnage de remplacement.
- Sous-titres français synchronisés avec la narration.
- Contrôles automatiques : durée, résolution, cadence, audio, sous-titres et niveau sonore.
- Artéfacts conservés 1 jour ; les versions validées sont publiées dans les Releases.

## Lancer une vidéo

1. Ouvrir l'onglet **Actions**.
2. Choisir **Wealth Factory FR — Production vidéo**.
3. Cliquer sur **Run workflow**.
4. Saisir le titre, l'accroche, le script et l'appel à l'action, tous en français.
5. Télécharger l'artéfact MP4 après validation.

Le script doit contenir au moins 30 mots. Pour un Short de 30 à 45 secondes, viser environ 70 à 100 mots parlés.

## Lancer un lot

Le même workflow accepte de 1 à 5 vidéos dans un lot JSON. Les vidéos sont rendues sur un runner GitHub standard et les sorties sont vérifiées avant publication.

## Budget et sécurité

- Aucun service IA payant, API de génération payante ou machine cloud persistante.
- Utilisation de GitHub Actions standard, dans les limites du compte GitHub.
- Aucun secret n'est nécessaire pour lancer le rendu.
- Ne jamais publier de jeton GitHub, de clé privée ou de donnée personnelle dans le dépôt.

## Structure

- `render.py` : moteur de rendu, narration, animation et export.
- `motion_scene.py` : scènes animées.
- `scripts/render_batch.py` : rendu et validation des lots.
- `assets/` : poses officielles de Student Hustler.
- `tests/` : tests unitaires et scénario de contrôle en français.
- `.github/workflows/` : production et intégration continue.

## Développement local

Python 3.11, FFmpeg et les dépendances de `requirements.txt` sont nécessaires. Le workflow télécharge automatiquement le modèle vocal Kokoro et son pack de voix.


## Production Wealth Factory FR

Le rendu français est déclenché automatiquement à chaque mise à jour de `wealth-factory-fr`. La production utilise la voix française Kokoro, la mascotte officielle Student Hustler et la palette bleu nuit, blanc et orange.


<!-- Production rerender trigger: brighter master, content unchanged. -->
