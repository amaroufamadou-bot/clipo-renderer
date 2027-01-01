# Wealth Factory / Clipo Renderer — sécurité et intégration des personnages

Date: 2027-01-01  
Scope: revue statique ciblée du dépôt `amaroufamadou-bot/clipo-renderer`, du workflow cloud de production, du pipeline de rendu et des garde-fous du casting. Cette revue n'est pas un pentest externe ni une certification de sécurité.

## Résumé exécutif

- Les 8 fichiers de référence visuelle (4 fiches + 4 planches d'expressions) sont désormais versionnés dans `assets/characters/`.
- Les quatre identifiants vocaux secondaires sont liés à leur `character_id` respectif et vérifiés contre le manifeste.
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

Les références locales sont des planches multi-vues. Elles ne doivent pas être utilisées comme sprites détourés sans extraction, contrôle de l'alpha, préparation des poses et validation humaine.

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
- Constat: certaines dépendances n'ont pas de version exacte et aucun lockfile/hash global n'est présent.
- Risque: un rendu peut récupérer une version différente d'un paquet entre deux exécutions; audit de vulnérabilités et reproductibilité moins fiables.
- Recommandation: produire un lockfile avec hashes, exécuter `pip-audit` à chaque PR et mettre à jour les dépendances par lots vérifiés.

### WF-SEC-06 — Absence de routage vocal multiacteur en production
- Sévérité fonctionnelle: bloquant pour la fonctionnalité demandée.
- Constat: `render.py` synthétise encore une seule prise continue Benjamin avec VoxCPM2; le manifeste n'active pas de changement de voix par segment.
- Risque: afficher Naya/Max/Monsieur Frais/Elias pendant que Benjamin parle créerait une incohérence visage/voix.
- Mesure de sécurité: les quatre personnages restent désactivés. Chaque segment multiacteur doit déclarer un `character_id` explicite; aucune inférence par ordre de scène n'est permise.
- Dépendance restante: intégration serveur ElevenLabs avec secret stocké dans GitHub Actions, assemblage audio par segment, alignement des sous-titres, contrôle des chevauchements et tests de non-mélange. Aucun secret API n'est écrit dans le dépôt.

### WF-SEC-07 — Références visuelles non encore converties en sprites de production
- Sévérité fonctionnelle: bloquant pour l'animation des personnages secondaires.
- Constat: les fichiers intégrés sont des planches JPEG multi-vues avec fond; ce ne sont pas des PNG/WebP transparents, rigs ou ensembles de poses.
- Risque: un recadrage naïf peut couper le corps, faire varier le visage ou introduire le fond de la planche dans la scène.
- Recommandation: générer/extraire des poses individuelles sur fond transparent, vérifier les dimensions, l'alpha et les proportions, puis valider chaque personnage sur plusieurs frames.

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

L'intégration des références et des garde-fous d'identité est réalisée. L'intégration audiovisuelle complète des personnages secondaires ne l'est pas encore. Le statut correct reste donc **références locales intégrées / multivoix et sprites en attente / production secondaire bloquée**.
