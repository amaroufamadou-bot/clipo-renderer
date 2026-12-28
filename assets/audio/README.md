# Wealth Factory — bibliothèque audio

Cette bibliothèque est générée localement dans GitHub Actions à chaque rendu, sans abonnement, téléchargement tiers ni échantillon soumis à une licence externe.

## Catégories générées
- `ambience-bed.wav` : fond instrumental discret, continu et sans voix.
- `transition-whoosh.wav` : transitions et changements de plans.
- `impact-deep.wav` : impacts graves pour les titres et les révélations.
- `chapter-sting.wav` : signature sonore des trois actes.
- `editorial-click.wav` : accents ponctuels sur les chiffres et mots-clés.
- `short-riser.wav` : montée courte avant une révélation.

Les fichiers sont synthétisés par `scripts/build_audio_library.py` avec Python standard. Ils sont originaux et reproductibles. Les WAV générés sont des artefacts de build, pas des binaires committés dans Git.

## Mixage
Le fond est ajouté après assemblage, à faible niveau, avec priorité à la narration. Les effets ponctuels restent courts et ne doivent jamais masquer la voix. Sortie audio finale : AAC stéréo 48 kHz.
