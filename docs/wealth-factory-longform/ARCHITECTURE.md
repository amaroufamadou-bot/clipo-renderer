# Wealth Factory Studio — moteur long format

Statut : architecture initiale, isolée de la production courte.
Branche : `wealth-factory-longform`
Dépôt : `amaroufamadou-bot/clipo-renderer`

## 1. Objectif produit

Produire des documentaires narratifs en français de 20 à 30 minutes, au format YouTube horizontal 16:9 (1920×1080), avec narration longue, recherche d'images et de séquences animées, graphiques explicatifs et présentateur 3D récurrent.

Le personnage intervient régulièrement comme présentateur : ouverture, transitions entre chapitres, explications clés et conclusion. Il ne reste pas à l'écran pendant toute la vidéo. Les scènes documentaires utilisent principalement des images, séquences d'illustration, infographies et animations de données.

## 2. Invariants de sécurité et de non-régression

- Ne pas modifier, renommer ou supprimer `.github/workflows/batch-render.yml`, `.github/workflows/render-video.yml`, les scripts courts, les sprites 2D, les vidéos publiées ou les Releases existantes.
- Le moteur long format possède ses propres fichiers, configuration, répertoires de sortie, cache et identifiant de concurrence.
- Aucun déclenchement automatique depuis les workflows courts et aucun partage de fichiers temporaires entre moteurs.
- Les premiers rendus sont des prévisualisations téléchargeables comme artefacts ; publication YouTube ou Release uniquement après validation humaine explicite.
- Aucun secret API dans le dépôt, les scripts, les logs ou les fichiers de configuration versionnés.
- Les images/vidéos externes doivent avoir une provenance et une licence compatibles avec l'usage prévu. Conserver URL source, auteur, licence, date de récupération et attribution exigée.

## 3. Architecture logique

```text
Sujet + brief
   │
   ▼
Recherche documentaire ──► sources factuelles / registre des affirmations
   │
   ▼
Scénario chapitré (2 600–4 500 mots)
   │
   ├──► segmentation en unités de narration
   │       └──► TTS français par segments ──► WAV ──► assemblage + contrôle
   │
   ├──► plan visuel par segment
   │       ├──► recherche d'images / vidéos avec licences
   │       ├──► infographies / graphiques / cartes
   │       └──► interventions du présentateur 3D
   │
   ▼
Timeline éditoriale (durées, médias, transitions, sous-titres)
   │
   ▼
Rendu par chapitres / segments ──► assemblage FFmpeg
   │
   ▼
Contrôle qualité audio, vidéo, sous-titres, droits et durée
   │
   ▼
Artefact MP4 + SRT + sources + rapport QA
   │
   ▼
Validation humaine ──► publication séparée
```

## 4. Modules proposés

| Module | Responsabilité | Sorties |
|---|---|---|
| `research/` | Collecter les sources et structurer les faits | registre des sources et affirmations |
| `script/` | Structurer le récit, chapitres, transitions et CTA | script JSON/Markdown |
| `voice/` | TTS segmenté, reprises, normalisation et assemblage | WAV master + timecodes |
| `visuals/search/` | Recherche via API autorisées et catalogues ouverts | médias candidats + métadonnées de licence |
| `visuals/graphics/` | Graphiques, chronologies, schémas et titres | assets PNG/SVG |
| `character3d/` | Rendu du présentateur depuis un modèle 3D riggé | plans alpha/vidéo par intervention |
| `timeline/` | Associer narration, médias, durées et transitions | timeline JSON |
| `render/` | Composer les plans et assembler les chapitres | MP4 horizontal |
| `qa/` | Vérifier médias, audio, sous-titres et droits | rapport de validation |

Cette arborescence est une cible d'implémentation ; cette première étape ne remplace aucun module de production existant.

## 5. Présentateur 3D

Le personnage 3D est un nouvel asset distinct de la mascotte 2D Student Hustler déjà approuvée. Ne pas convertir ni écraser les sprites existants.

Spécification de production :
- personnage original avec identité visuelle Wealth Factory, silhouette et tenue constantes ;
- modèle 3D riggé, expressions faciales, synchronisation labiale et mouvements de mains ;
- cadrages réutilisables : plan taille, plan poitrine, plein pied et profil ;
- animations courtes réutilisables : parler, présenter un graphique, pointer, réfléchir, transition et conclusion ;
- rendu avec fond transparent (alpha) lorsque possible, pour incrustation sur les décors ;
- conserver le modèle source, rig, textures, licence et version.

La génération des plans doit être pilotée par des instructions de scène et des timecodes. Le personnage intervient à des moments éditorialement utiles, typiquement toutes les 1 à 3 minutes selon le récit, sans fréquence rigide.

**Dépendance bloquante avant animation réelle :** disposer d'un modèle 3D original riggé et autorisé. L'architecture ne prétend pas qu'un tel modèle existe déjà dans le dépôt.

## 6. Recherche d'images et d'animations

Ordre de préférence :
1. médias fournis/validés par l'éditeur ;
2. bibliothèques avec API et licence vérifiable (par exemple Pexels, Wikimedia Commons, Pixabay, selon leurs conditions en vigueur) ;
3. animations originales produites par le moteur (graphiques, cartes, chronologies, diagrammes) ;
4. vidéos générées uniquement si un fournisseur gratuit et autorisé est disponible et que le rendu est reproductible.

Pour chaque média, enregistrer : identifiant, URL d'origine, auteur, licence, attribution, date d'accès, requête de recherche, usage prévu et empreinte du fichier. Ne pas contourner les restrictions d'accès, scraper des comptes privés ou réutiliser des contenus YouTube protégés. Les réseaux sociaux professionnels ne sont pas une banque d'images libre de droits.

Prévoir une recherche assistée par chapitre et par phrase, avec validation des médias avant le rendu final. Les clés d'API éventuelles sont facultatives et injectées via GitHub Secrets.

## 7. Audio long

- Découper le texte en segments courts aux frontières de phrases/paragraphes pour éviter les limites des moteurs TTS.
- Générer chaque segment indépendamment, conserver les métadonnées et reprendre uniquement les segments échoués.
- Assembler dans l'ordre, normaliser le niveau sonore et vérifier silences, clipping, durée et intégrité.
- Générer les sous-titres depuis les segments et leurs timecodes ; ne pas supposer que la durée audio est proportionnelle au nombre de mots.
- Prévoir une voix française sélectionnable ; ne pas remplacer la voix ni le cache des workflows existants.

Cible éditoriale indicative : 130–150 mots/minute, soit environ 2 600–3 000 mots pour 20 minutes et 3 900–4 500 mots pour 30 minutes.

## 8. Format et montage

- master YouTube : 1920×1080, 16:9, H.264 MP4, AAC 48 kHz ;
- fréquence d'images constante, cible initiale 25 ou 30 fps à figer après un rendu test ;
- chapitres avec transitions visuelles, alternance de plans et sous-titres lisibles ;
- musique et effets uniquement avec droits d'utilisation vérifiés ;
- éviter les images fixes prolongées : mouvement de caméra, recadrage, animation de données et changement de plans motivés par le récit.

## 9. Exécution GitHub Actions

Le workflow long format devra être distinct, déclenché manuellement au départ, avec :
- validation du brief et du JSON avant toute génération ;
- concurrence propre au moteur long format (un rendu lourd à la fois) ;
- cache séparé pour modèles TTS et ressources réutilisables ;
- rendu par chapitres pour limiter les reprises coûteuses ;
- timeout adapté, journalisation concise et artefacts de prévisualisation ;
- aucune publication automatique ;
- tests unitaires et smoke test sur un extrait de 60–90 secondes avant le premier documentaire complet.

Les runners GitHub gratuits ont des limites de durée, mémoire, stockage et disponibilité. Un rendu 3D complet de 20–30 minutes peut dépasser ces limites. Le pipeline doit donc mesurer chaque étape, réutiliser les rendus intermédiaires et commencer par des scènes 3D courtes. Le temps et la faisabilité seront confirmés par le pilote, pas présumés.

## 10. Phases d'implémentation

1. Contrat de données, schéma de projet et validateur de brief.
2. Script chapitré + TTS français segmenté + sous-titres.
3. Recherche d'images avec registre de licences et cache local de job.
4. Timeline et montage 16:9 avec graphiques originaux.
5. Intégration du présentateur 3D après validation du modèle riggé.
6. QA automatique et rendu pilote de 5 minutes.
7. Tests 10 minutes, puis 20–30 minutes et mesure des limites GitHub Actions.

## 11. Critères d'acceptation du pilote

- le workflow long format peut être déclenché sans appeler les workflows courts ;
- un projet de test produit un MP4 horizontal, un SRT, les crédits et un rapport QA ;
- chaque média externe possède une provenance et une licence enregistrées ;
- la narration est complète, dans le bon ordre, sans segment manquant ;
- le personnage apparaît à plusieurs moments comme présentateur ;
- les erreurs peuvent être reprises par chapitre ;
- les anciens workflows, assets et vidéos sont inchangés.

## 12. Hors périmètre de cette architecture initiale

Pas de publication automatique sur YouTube, pas de dépendance à un service payant obligatoire, pas de scraping LinkedIn, pas de remplacement de la voix ou du personnage des vidéos courtes, pas de promesse de rendu 3D 30 minutes sur runner gratuit avant mesure.
