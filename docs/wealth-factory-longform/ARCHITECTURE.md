# Wealth Factory Economy — moteur documentaire long format

Statut : premier moteur exécutable ajouté dans `longform/`.
Dépôt : `amaroufamadou-bot/clipo-renderer`
Branche de travail : `wealth-factory-longform`

## Séparation des produits

Ce dépôt porte les formats économiques : Shorts existants et documentaires horizontaux. Les workflows courts restent inchangés. Le studio de vidéos entièrement animées en 3D sera un projet indépendant, avec ses propres dépendances, assets, rendu et limites de calcul. Le moteur économique long format ne dépend donc pas d'un modèle 3D riggé.

## Pipeline actuellement implémenté

1. Lire un projet JSON et un script Markdown français.
2. Utiliser un enregistrement WAV fourni par l'éditeur ; à défaut, produire une voix provisoire française avec eSpeak NG.
3. Découper le récit en paragraphes/scènes et créer des cartes éditoriales animées à partir de graphismes originaux.
4. Assembler la vidéo horizontale 1920×1080 avec FFmpeg.
5. Générer un SRT aligné par paragraphe, un inventaire de crédits et un rapport QA.
6. Publier les fichiers comme artefact GitHub Actions téléchargeable ; aucune publication YouTube.

Workflow : `.github/workflows/wealth-factory-longform.yml`, déclenché manuellement.

## Structure

- `longform/render.py` : moteur de rendu.
- `longform/projects/<project>/script.md` : texte narratif.
- `longform/projects/<project>/narration.wav` : audio enregistré facultatif.
- `longform/projects/<project>/project.json` : configuration.
- `longform-output/` : MP4, SRT, crédits et QA.

## Limites connues du MVP

- Les sous-titres sont temporisés par paragraphe à partir du poids en mots ; ils ne sont pas encore synchronisés mot à mot.
- Les cartes graphiques originales constituent le système visuel initial. La recherche d'archives/stock sous licence, les graphiques de données et les plans vidéo viendront ensuite.
- eSpeak NG est une voix technique de secours, pas la voix définitive de la chaîne. L'audio enregistré par l'éditeur est prioritaire.
- Les rendus 20–30 minutes doivent être testés progressivement sur les runners GitHub gratuits. Le premier test doit rester court.
- Pas de génération 3D obligatoire dans ce moteur ; elle sera isolée dans Wealth Factory 3D Studio.

## Non-régression et droits

- Ne pas modifier `.github/workflows/batch-render.yml` ni `.github/workflows/render-video.yml`.
- Ne pas modifier les sprites, scripts, vidéos ou Releases des Shorts.
- Les médias externes futurs devront comporter source, auteur, licence, date d'accès et attribution exigée.
- Aucun secret dans le dépôt ; les clés éventuelles passent par GitHub Secrets.
- Aucun scraping de comptes privés ou contournement de licence.
- Validation humaine requise avant toute publication.
