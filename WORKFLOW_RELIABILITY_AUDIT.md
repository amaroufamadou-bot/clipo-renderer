# CLIPO — audit de fiabilité des workflows vidéo

**État au 31 décembre 2026, après les correctifs du 31 décembre.** Ce document distingue les tests automatisés, les rendus terminés et les vidéos réellement inspectées. Un test vert n'est pas une preuve de qualité finale.

## Incidents identifiés et correctifs

| Projet / composant | Défaut observé | Correctif appliqué | Protection ajoutée |
|---|---|---|---|
| Wealth Factory | Voix trop rapide ; sous-titres décalés entre phrases ; fin audio/CTA incohérente | Synthèse par phrase, durée WAV mesurée, 4 mots max par cue, cible native 128–140 WPM, maintien final inclus dans la piste voix | Tests d'assemblage WAV, de cadence et de bornes de sous-titres |
| Léo & Mia | Le flux narration était consommé plusieurs fois comme entrée sidechain, ce qui cassait le graphe FFmpeg | Routage explicite par asplit=3 vers les détecteurs musique/SFX et le mixage voix | Test de contrat du graphe + exécution FFmpeg réelle du mixage trois pistes dans les tests CI |
| Léo & Mia | Personnages trop plats, peu expressifs et visuellement éloignés de la planche de référence | Identités et palettes verrouillées, visages/yeux/sourcils/bouches expressifs, gestes et émotions par scène, brume/rayons/particules et cadrage plus dynamique | Tests d'images distinctes par émotion, tests de palette et d'identité |
| Ranked Arena | QA cherchait l'ancien dossier `bruce-inspired` alors que le renderer générait `ren` | Le contrôle importe désormais la liste canonique `CHARACTERS` et valide les dossiers générés par cette source unique | Test de contrat renderer/workflow exécuté avant téléchargement du modèle vocal |
| Ranked Arena | Diagnostics non conservés lorsqu'un contrôle final échouait | Étape d'upload des diagnostics déplacée après les contrôles | Artefact de diagnostic exécuté avec `if: failure()` après les gates |
| CLIPO Studio | Échappement des apostrophes dans le bouton projet provoquant SyntaxError: Unexpected string | Remplacement du gestionnaire inline par un attribut data-project et délégation d'événement | node --check et tests smoke passés sur les runs #52942039737 et #52942039733 |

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

## Exécutions en cours au dernier contrôle

- Wealth Factory / épisode Ren : run #52941098311, rendu/QA encore en cours ; aucun MP4 final validé.
- Léo & Mia : run #52942351334 ; tests terminés avec succès, rendu lancé. Ce run contient le correctif FFmpeg asplit=3, le buffer SFX compact et jusqu'à sept tentatives natives Kokoro.
- Ranked Arena : run #52940888086, rendu encore en cours ; aucun MP4 final validé.
- CLIPO Studio : PR #94, tests automatisés réussis sur #52942039737 et #52942039733. La revue visuelle navigateur et le déploiement public restent à faire.

## Mesure récente des échecs — fenêtres de 30 exécutions

Les chiffres ci-dessous sont par workflow GitHub, non par vidéo individuelle. Les annulations volontaires sont exclues du dénominateur ; les petits échantillons ne permettent pas de promettre 0 %.

| Projet / workflow | Succès | Échecs | Annulés | En cours | Échec parmi les exécutions terminées |
|---|---:|---:|---:|---:|---:|
| Wealth Factory — batch render | 7 | 0 | 7 | 0 | 0 % (7 terminées) |
| Wealth Factory — tests renderer | 12 | 1 | 1 | 0 | 7,7 % (13 terminées) |
| Wealth Factory — production cloud | 0 | 0 | 0 | 2 | Non mesurable |
| Ranked Arena — génération épisode | 2 | 2 | 6 | 1 | 50 % (4 terminées) |
| Ranked Arena — tests renderer | 12 | 2 | 5 | 0 | 14,3 % (14 terminées) |
| Léo & Mia — génération épisode | 0 | 4 | 25 | 1 | 100 % (4 terminées) |

Léo & Mia présente le signal d'alerte le plus élevé : les quatre exécutions terminées dans cette fenêtre ont échoué, pour trois causes techniques distinctes (génération TTS hors plage, SFX de test silencieux sur une durée trop courte, graphe sidechain FFmpeg invalide). Les correctifs correspondants sont maintenant dans le dépôt ; le dernier run #52942351334 a passé la suite de tests et doit encore réussir le rendu complet.

Ranked Arena conserve deux échecs de génération à diagnostiquer et deux échecs de tests dans sa fenêtre. Le contrôle de planches de personnages qui échouait sur l'ancien nom bruce-inspired a été corrigé dans le workflow courant ; la confirmation exige la fin du run #52940888086.

Le workflow Wealth Factory batch a sept succès et aucun échec technique dans la fenêtre ; les sept annulations sont des runs remplacés ou interrompus, pas des rendus ratés.

## Mesure du taux d'échec

Ne pas annoncer « 0 % » sur un petit échantillon ni assimiler les annulations de rendus obsolètes à des échecs techniques. Le taux doit être calculé sur les exécutions terminées, hors annulations volontaires, avec un dénominateur explicite et une fenêtre d'au moins 30 exécutions par projet. Le but opérationnel est de réduire les échecs évitables par validation précoce, reprises réseau bornées, contrats testés et conservation des diagnostics — pas de promettre une absence absolue d'échec.

## Limites actuelles

- Les vidéos des runs en cours ne sont pas encore validées tant que les artefacts MP4 n'ont pas été téléchargés et inspectés.
- Les taux ci-dessus sont des taux de workflow GitHub terminés, pas des taux de rejet éditorial ni des taux de vidéos publiables. Pour un taux par vidéo, compter chaque vidéo soumise dans le lot, y compris les échecs partiels, avec un identifiant unique et un rapport de QA.
- Les nouveaux personnages Léo/Mia doivent encore passer une revue humaine du MP4 complet pour confirmer que le rendu est suffisamment proche de la référence.
- Le dashboard CLIPO est un workspace local-first, pas encore un SaaS multi-utilisateur ni un éditeur multipiste.
- Le score de parité Faceless.so est désormais fixé à 58/100 dans `FACeless_PARITY_AUDIT.md` ; ce chiffre reste distinct de la fiabilité CI et n'augmente qu'après validation fonctionnelle.


## Contrôle complémentaire — 31 décembre 2026, 20:19 UTC

- **Renderer tests #1141** — succès sur le commit `da28d56726f59033cd10e5dd9cc9a14a423dbf0d` ; 342 tests exécutés, tous réussis. Le contrôle de cadence vocale est donc vert sur cette révision. Le run #1138 en échec est antérieur et ne représente pas l'état du dernier commit.
- **Wealth Factory cloud production #383** — toujours dans l'étape de rendu et de QA au dernier contrôle. Les étapes de validation du brief, installation, restauration de la référence vocale, installation du pack officiel de mascotte et préflight sont réussies. Aucun MP4 final n'est encore déclaré validé.
- **CLIPO Studio PR #94** — reste ouverte et non fusionnée. Son ancien run de validation n'est pas une preuve suffisante pour fusionner ou créditer le point Studio ; il faut une CI actuelle sur la tête de PR et une vérification navigateur du déploiement correspondant.
- **Score Faceless** — reste à 58/100. Le succès de 342 tests confirme la stabilité de la révision, mais n'ajoute pas en soi de fonctionnalité au score.


## Contrôle complémentaire — 31 décembre 2026, 20:22 UTC

- **Renderer tests #1142** — run `53032230445`, terminé avec succès ; le job `test` est vert. La compilation des sources Python et l'étape de tests unitaires sont terminées sans échec.
- **Clipo code checks #1623** — run `53032230446`, terminé avec succès.
- **Wealth Factory cloud production #383** — run `53031212053`, job `164207821631` toujours en cours à l'étape 11/15 « Render and run mandatory QA ». Aucun artefact n'est encore listé pour ce run ; aucun MP4 final n'est donc disponible pour inspection à ce contrôle. Les journaux du job ne sont pas accessibles via l'API d'artefacts de logs à cet instant.
- **Déclenchement #385 / issue #118** — aucun job n'est retourné par la liste des jobs ; ce déclenchement ne constitue pas une preuve d'exécution ou de fonctionnalité.
- **CLIPO Studio PR #94** — reste ouverte et non fusionnée. Sa tête est toujours l'ancien commit `ec52212294277ba37b9b58e9489b49a4568d7f06`, et la validation du déploiement courant en navigateur reste nécessaire.
- **Score Faceless** — maintenu à **58/100**. Les contrôles CI verts attestent de la stabilité de la révision, mais n'ajoutent pas de capacité produit à eux seuls.
