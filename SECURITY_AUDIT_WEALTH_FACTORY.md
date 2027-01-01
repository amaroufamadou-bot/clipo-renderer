# Wealth Factory / Clipo Renderer — sécurité et intégration des personnages

Date: 2027-01-01  
Scope: revue statique ciblée du dépôt `amaroufamadou-bot/clipo-renderer`, du workflow cloud de production, du pipeline de rendu et des garde-fous du casting. Cette revue n'est pas un pentest externe ni une certification de sécurité.

## Résumé exécutif

- Les 12 fichiers visuels (4 fiches + 4 planches d'expressions + 4 portraits) sont désormais versionnés dans `assets/characters/`.
- Les quatre identifiants vocaux secondaires sont liés à leur `character_id` respectif et vérifiés contre le manifeste. Le moteur ne les utilise pas encore pour produire de l'audio : aucune parole secondaire n'est générée, donc aucun mélange de voix n'est possible.
- Student Hustler conserve ses assets HD approuvés et Benjamin / VoxCPM2. Aucune modification de ses fichiers ou de son routage vocal n'a été effectuée.
- Le moteur de production reste volontairement sur une narration Benjamin continue. Les quatre personnages secondaires ne sont PAS activés en production : les images sont des planches de référence, pas des sprites transparents riggés, et le moteur ne possède pas encore de routage multivoix de bout en bout.
- Le workflow a été durci contre l'injection par chemin de brief et contre la persistance du jeton GitHub dans le checkout.
- Les risques résiduels ci-dessous doivent être traités avant d'activer les personnages secondaires ou de considérer le projet comme prêt pour une exploitation commerciale.

## État des personnages

| Personnage | Références locales | Voix dédiée | Production |
|---|---|---|---|
| Student Hustler | Pack HD original inchangé | Benjamin / VoxCPM2 | Activé |
| Naya | Fiche + expressions | ElevenLabs, ID dédié | Bloqué |
| Max | Fiche + expressions | ElevenLabs, ID dédié | Bloqué |
| Monsieur Frais | Fiche + expressions | ElevenLabs, ID dédié | Bloqué |
| Elias | Fiche + expressions (lunettes conservées) | ElevenLabs, ID dédié | Bloqué |

Les fiches et planches restent des références multi-vues. Les quatre portraits séparés sont maintenant utilisés comme caméos silencieux facultatifs dans `motion_scene.py`, sur affectation explicite par scène. Ils ont un fond intégré et ne sont pas des sprites transparents riggés; l'animation articulée et le lip-sync restent à faire.

## Constatations de sécurité

### WF-SEC-01 — Entrée de chemin du workflow et injection dans les fichiers d'environnement
- Sévérité initiale: élevée (surface d'injection dans les sorties GitHub Actions).
- Fichiers: `.github/workflows/wealth-factory-cloud.yml`.
- Risque: `brief_path` provient d'une entrée de workflow ou d'un titre d'issue; l'écriture d'une valeur non contrainte dans `GITHUB_ENV` / `GITHUB_OUTPUT` peut corrompre les variables et sorties des étapes suivantes.
- Correction appliquée: liste blanche stricte `episodes/<slug>/brief.json`, validation du slug d'épisode, passage du chemin de rendu via une variable d'environnement et non interpolation directe dans une commande shell.
- Vérification: test de régression dans `tests/test_wealth_factory_visual_identity.py`; préparation du brief vérifie également que le fichier résolu reste dans le dépôt.

### WF-SEC-02 — Jeton GitHub persistant dans le checkout
- Sévérité initiale: moyenne.
- Fichier: `.github/workflows/wealth-factory-cloud.yml`.
- Risque: un jeton de checkout avec permissions étendues peut rester disponible dans la configuration Git locale.
- Correction appliquée: `actions/checkout` utilise désormais `persist-credentials: false`. Le jeton est fourni explicitement uniquement aux étapes qui téléchargent l'artefact vocal approuvé ou créent l'issue de revue.

### WF-SEC-03 — Permissions d'écriture trop larges au niveau du workflow
- Sévérité résiduelle: moyenne.
- Fichier: `.github/workflows/wealth-factory-cloud.yml`.
- Constat: `issues: write` est nécessaire à la création de l'issue de revue, mais il est accordé à l'ensemble du job de rendu.
- Recommandation: déplacer la création de l'issue dans un job séparé, dépendant du succès du rendu, avec seulement `issues: write`; conserver `contents: read` et `actions: read` sur le job de rendu.

### WF-SEC-04 — Actions GitHub référencées par tags mouvants
- Sévérité résiduelle: moyenne.
- Constat: les actions tierces sont référencées par tags de version (`@v4`, `@v5`) plutôt que par SHA de commit immuable.
- Risque: une modification du tag en amont pourrait changer le code exécuté.
- Recommandation: épingler chaque action à un SHA complet vérifié et automatiser les mises à jour contrôlées.

### WF-SEC-05 — Dépendances Python non verrouillées intégralement
- Sévérité résiduelle: moyenne.
- Fichiers: `requirements.txt`, `requirements-tts.txt`.
- Constat: Pillow a été mis à niveau de 11.1.0 vers la dernière version publiée disponible, 13.0.0. Le scanner signale encore CVE-2026-137940; aucune version PyPI corrigée n'est disponible dans l'index consulté. Le workflow documente une exception limitée : le dépôt ne fait aucun appel à `PIL.ImageMath`, et un contrôle statique bloque toute introduction future de cet usage. L'exception doit être retirée dès qu'un correctif éditeur est publié. VoxCPM est épinglé à 2.0.3. Les autres dépendances restent partiellement transitives et aucun lockfile/hash global n'est présent.
- Constat complémentaire: le rapport TTS dédié identifie deux dépendances vulnérables dans la pile VoxCPM : `datasets 3.6.0` (CVE-2026-66007 / PYSEC-2026-3716, traversal dans les builders de dossiers; correction référencée en 5.0.1) et `fsspec 2025.3.0` (CVE-2026-104851 / PYSEC-2026-4217, exécution de code via `ReferenceFileSystem`; correction référencée en 2026.6.0). VoxCPM 2.0.3 déclare `datasets>=3,<4`, ce qui bloque l'upgrade direct de datasets vers 5.x. Le code du renderer n'utilise pas directement les builders de datasets ni `ReferenceFileSystem`; cela réduit l'exposition mais ne supprime pas le risque de dépendance installée. Garder la pile TTS séparée et ne pas accepter de catalogues Kerchunk / références fsspec non fiables.
- Recommandation: produire un lockfile avec hashes, exécuter `pip-audit` à chaque PR et mettre à jour les dépendances par lots vérifiés. L'exception CVE-2026-137940 est explicite et vérifiée par un grep CI; elle ne signifie pas que Pillow est exempt de risque.

### WF-SEC-06 — Absence de routage vocal multiacteur en production
- Sévérité fonctionnelle: bloquant pour la fonctionnalité demandée.
- Constat: `render.py` synthétise encore une seule prise continue Benjamin avec VoxCPM2. Les caméos visuels peuvent être assignés par scène, mais ils restent muets.
- Risque: afficher un personnage secondaire comme s'il parlait alors que Benjamin est audible créerait une incohérence visage/voix.
- Mesure de sécurité: les caméos sont explicitement visuels et silencieux; les quatre voix secondaires restent réservées mais non utilisées. Chaque future réplique devra déclarer un `character_id` explicite; aucune inférence par ordre de scène n'est permise.
- Dépendance restante: intégration serveur ElevenLabs avec secret stocké dans GitHub Actions, assemblage audio par segment, alignement des sous-titres, contrôle des chevauchements et tests de non-mélange. Aucun secret API n'est écrit dans le dépôt.

### WF-SEC-07 — Références visuelles non encore converties en sprites animables
- Sévérité fonctionnelle: bloquant pour l'animation articulée des personnages secondaires.
- Constat: les quatre portraits individuels sont intégrés et peuvent être affichés comme caméos cadrés. Les fiches de référence sont des planches JPEG multi-vues; aucun sprite PNG/WebP transparent, rig ou jeu de poses articulées n'est encore fourni.
- Risque: tenter un lip-sync ou une animation corporelle directement à partir d'une image fixe peut déformer l'identité ou donner une animation pauvre.
- Recommandation: générer/extraire des poses individuelles sur fond transparent, vérifier l'alpha et les proportions, puis valider chaque personnage sur plusieurs frames.

### WF-SEC-08 — Validation visuelle automatique limitée
- Sévérité résiduelle: faible à moyenne.
- Constat: les tests vérifient les fichiers, leur décodage, les mappings et l'unicité des voix; ils ne peuvent pas prouver automatiquement que chaque image conserve parfaitement l'identité faciale.
- Recommandation: contrôle humain des planches, puis contact sheet de rendu avec comparaison aux références approuvées.

## Contrôles existants observés

- Les commandes FFmpeg/Python inspectées utilisent des listes d'arguments plutôt que `shell=True`.
- La préparation d'épisode résout le chemin du brief et le limite à l'arborescence du dépôt.
- Le QA vidéo valide les chemins de ressources du manifeste à l'intérieur du dossier de rendu.
- Le workflow de production ne publie pas automatiquement la vidéo; une revue humaine est requise.
- Les personnages secondaires sont bloqués par défaut et les identifiants de voix sont uniques.
- Le chemin Student Hustler / Benjamin est verrouillé par les tests.

## Actions recommandées avant mise en production multivoix

1. Séparer le job de revue avec permissions `issues: write`.
2. Épingler les actions GitHub à des SHA immuables.
3. Verrouiller les dépendances et automatiser `pip-audit` + Bandit.
4. Produire des sprites transparents individuels pour chaque personnage et valider les visages.
5. Implémenter le rendu audio par segments avec `character_id` explicite et secret ElevenLabs dans le gestionnaire de secrets GitHub.
6. Ajouter des tests E2E avec alternance des cinq personnages, contrôle de voix par segment, sous-titres, synchronisation et comparaison visuelle.
7. N'activer le casting secondaire qu'après réussite de tous les tests et revue MP4.

## Conclusion

L'intégration des références locales, des portraits de caméo et des garde-fous d'identité est réalisée. Le rendu peut afficher un caméo silencieux explicitement affecté à une scène. L'intégration audiovisuelle multivoix et les sprites animables ne sont pas encore réalisés. Le statut correct reste donc **caméos visuels disponibles / voix secondaires réservées mais bloquées / animation articulée en attente**.
