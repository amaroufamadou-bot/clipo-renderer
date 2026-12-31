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

Le workflow **Wealth Factory FR — Vidéos longues 16:9** produit des masters natifs 1920 × 1080, 30 i/s, en français, sur la branche \`wealth-factory-long-form\`.

- Le rendu assemble une piste audio PCM stéréo 48 kHz continue, puis encode l'AAC une seule fois à la fin afin d'éviter les discontinuités entre phrases.
- Les sous-titres avancent aussi pendant les cartons de chapitre, sans afficher de texte sur ces cartons.
- Les longues phrases sont découpées en unités de performance de 14 mots maximum, en préservant la ponctuation et les pauses naturelles.
- Les textes ne sont jamais tronqués silencieusement : le rendu échoue si un bloc ne peut pas être affiché intégralement.
- Les scènes alternent les compositions et intègrent des illustrations financières symboliques originales, sans chiffres inventés ; la synthèse vocale est pré-générée avec une concurrence limitée.
- La musique et les ambiances continues sont désactivées dans le master de diagnostic ; seul un whoosh discret marque les changements de chapitre.
- Les contrôles finaux vérifient les flux H.264/AAC, la résolution, l'échantillonnage, la synchronisation A/V et l'ordre des sous-titres.
- Les livraisons restent en **Release brouillon**. Aucune publication YouTube automatique n'est effectuée.

## Déclenchement automatique

GitHub ne lance les événements schedule que depuis la branche par défaut. Le workflow « Wealth Factory FR — planificateur cloud », présent sur main, déclenche donc le workflow de production sur wealth-factory-fr à 08:00 et 16:00 UTC. Il est également possible de le lancer manuellement depuis Actions.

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
