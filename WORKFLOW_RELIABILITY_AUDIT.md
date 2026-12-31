# CLIPO — audit de fiabilité des workflows vidéo

**État au 31 décembre 2026, 09:40 UTC.** Ce document distingue les tests automatisés, les rendus terminés et les vidéos réellement inspectées. Un test vert n'est pas une preuve de qualité finale.

## Incidents identifiés et correctifs

| Projet / composant | Défaut observé | Correctif appliqué | Protection ajoutée |
|---|---|---|---|
| Wealth Factory | Voix trop rapide ; sous-titres décalés entre phrases ; fin audio/CTA incohérente | Synthèse par phrase, durée WAV mesurée, 4 mots max par cue, cible native 128–140 WPM, maintien final inclus dans la piste voix | Tests d'assemblage WAV, de cadence et de bornes de sous-titres |
| Léo & Mia | Graphe FFmpeg de sidechain invalide sur la piste SFX | Compresseur sidechain alimenté par la piste narration comme détecteur pour la musique et les SFX | Test FFmpeg réel du mixage trois pistes, plus test de durée |
| Léo & Mia | Personnages trop plats, peu expressifs et visuellement éloignés de la planche de référence | Identités et palettes verrouillées, visages/yeux/sourcils/bouches expressifs, gestes et émotions par scène, brume/rayons/particules et cadrage plus dynamique | Tests d'images distinctes par émotion, tests de palette et d'identité |
| Ranked Arena | QA cherchait l'ancien dossier `bruce-inspired` alors que le renderer générait `ren` | Le contrôle importe désormais la liste canonique `CHARACTERS` et valide les dossiers générés par cette source unique | Test de contrat renderer/workflow exécuté avant téléchargement du modèle vocal |
| Ranked Arena | Diagnostics non conservés lorsqu'un contrôle final échouait | Étape d'upload des diagnostics déplacée après les contrôles | Artefact de diagnostic exécuté avec `if: failure()` après les gates |
| CLIPO Studio | Échappement des apostrophes cassant les gestionnaires JavaScript | Gestionnaires de projet et de fichiers corrigés | Test `node --check` du script du dashboard et tests smoke fonctionnels |

## Garde-fous obligatoires avant de déclarer une vidéo prête

1. Compilation Python et tests unitaires avant le téléchargement des modèles.
2. Préflight des données de l'épisode avant les étapes longues.
3. Smoke test des voix effectivement sélectionnées.
4. Contrôle du débit depuis la durée de parole réelle, sans accélération artificielle.
5. Contrôle de la durée audio, de la continuité de narration et des silences involontaires.
6. Décodage complet du MP4, dimensions, cadence, pistes audio et sous-titres.
7. Contrôle de synchronisation des sous-titres par phrase et limite de mots par cue.
8. Contrôle des niveaux audio, de la musique et des effets sonores.
9. Contact sheet et inspection humaine des personnages, décors, cadrages et transitions.
10. Artefact conservé même en cas d'échec QA, pour permettre un diagnostic reproductible.
11. Aucun upload YouTube ou publication publique sans approbation humaine explicite.

## Exécutions en cours

- Wealth Factory / épisode Ren (brief historiquement rangé sous `rank-800000000-bruce-lee`) : run #52941098311.
- Wealth Factory / épisode filet de sécurité : run #52939741961.
- Léo & Mia : run #52940542147 ; suite de tests terminée avec succès, rendu audio/vidéo en cours.
- Ranked Arena : run #52940888086 ; installation des dépendances en cours, tests de contrat prévus avant le modèle vocal.
- CLIPO Studio : PR draft #94 ; tests Python, smoke tests et syntaxe JavaScript passés sur le run #52940234845 ; revue manuelle navigateur et déploiement de la dernière révision encore en attente.

## Mesure du taux d'échec

Ne pas annoncer « 0 % » sur un petit échantillon ni assimiler les annulations de rendus obsolètes à des échecs techniques. Le taux doit être calculé sur les exécutions terminées, hors annulations volontaires, avec un dénominateur explicite et une fenêtre d'au moins 30 exécutions par projet. Le but opérationnel est de réduire les échecs évitables par validation précoce, reprises réseau bornées, contrats testés et conservation des diagnostics — pas de promettre une absence absolue d'échec.

## Limites actuelles

- Les vidéos des runs en cours ne sont pas encore validées tant que les artefacts MP4 n'ont pas été téléchargés et inspectés.
- Les nouveaux personnages Léo/Mia doivent encore passer une revue humaine du MP4 complet pour confirmer que le rendu est suffisamment proche de la référence.
- Le dashboard CLIPO est un workspace local-first, pas encore un SaaS multi-utilisateur ni un éditeur multipiste.
- Le score de parité Faceless.so reste à 57/100 tant que les nouvelles fonctions ne sont pas testées, déployées et validées ; objectif suivant : 65/100.
