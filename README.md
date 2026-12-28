# Wealth Factory FR — moteur vidéo

Moteur cloud de production de Shorts financiers en **français**. Le rendu s'exécute dans GitHub Actions avec Python, FFmpeg et des outils gratuits.

## Production Shorts

- Format vertical natif : 1080 × 1920, 30 i/s, MP4 H.264 + AAC 48 kHz.
- Voix française : Microsoft Edge TTS (fr-FR-HenriNeural), installée pendant le workflow.
- Direction artistique : bleu nuit, blanc et orange Wealth Factory.
- Mascotte : Student Hustler officiel en poses HD.
- Sous-titres synchronisés avec la narration.
- Contrôles : durée, résolution, cadence, audio, sous-titres, loudness et contrôle éditorial.
- Les lots incomplets sont refusés : aucune Release n'est créée si une vidéo échoue.
- Les livraisons sont créées en **Release brouillon**. Elles ne sont pas publiées publiquement avant vérification et action humaine.

## Lancer un lot

1. Ouvrir l'onglet **Actions**.
2. Choisir **Wealth Factory FR — Production vidéo**.
3. Cliquer sur **Run workflow**.
4. Coller un tableau JSON de 1 à 5 objets vidéo dans le champ batch_json, ou laisser le champ vide pour utiliser briefs/default_fr_batch.json.
5. Télécharger les fichiers depuis la Release brouillon après le rendu et les contrôler avant toute publication.

Chaque objet doit contenir au minimum title, hook, script et cta. Le seul format activé est short.

## Vidéos longues

Le rendu long format est **désactivé**. Le moteur de scènes actuel est portrait 1080 × 1920. L'ancien convertisseur ajoutait des bandes floutées autour d'une image portrait et ne constituait pas une véritable composition 16:9. Les vidéos longues ne seront réactivées qu'après la création et les tests d'un moteur paysage natif 1920 × 1080.

## Déclenchement automatique

GitHub ne lance les événements schedule que depuis la branche par défaut. La branche de production française n'étant pas la branche par défaut, le workflow de production est volontairement manuel. Un workflow planifié sur main devra déclencher la branche française pour réactiver l'automatisation sans fusionner les branches.

## Budget et sécurité

- Aucun GPU payant ni service de génération payant n'est utilisé par ce workflow.
- Utilisation de GitHub Actions standard, dans les limites du compte.
- Aucun secret n'est nécessaire pour le rendu.
- Les Releases de production sont des brouillons ; ne jamais publier un jeton GitHub, une clé privée ou une donnée personnelle dans le dépôt.
- Les anciennes Releases déjà publiées restent publiques et doivent être traitées séparément.

## Structure

- render.py : moteur de rendu, narration, animation et export.
- motion_scene.py : scènes animées.
- scripts/render_batch.py : chargement du lot, rendu et validations.
- briefs/default_fr_batch.json : lot par défaut éditable.
- assets/ : poses officielles de Student Hustler.
- tests/ : tests unitaires.
- .github/workflows/ : production et intégration continue.

## Développement

Python 3.11, FFmpeg et les dépendances de requirements.txt sont nécessaires.
