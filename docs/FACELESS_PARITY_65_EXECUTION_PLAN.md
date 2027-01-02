# Clipo — plan d'exécution au-delà de 68 % de couverture Faceless

Date de référence : 2 janvier 2027  
Branche : `clipo-saas-shell`  
Objectif : consolider au moins 68/100 puis dépasser ce niveau sur une grille de capacités vérifiées, sans compter les maquettes, les fonctions documentées mais non déployées, ni les workflows qui n'ont pas livré un MP4 contrôlé.

## Point de départ et règle de mesure

Le propriétaire du produit indique que Clipo a atteint 68/100 au dernier comparatif. Ce niveau devient la baseline de pilotage et le minimum à préserver. Il reste à rattacher chaque point à une preuve reproductible sur Preview avant de le qualifier de score certifié ; aucune fonctionnalité ne sera créditée uniquement parce qu'elle est annoncée.

L'architecture Clipo conserve une ancienne estimation de portefeuille de 57/100. Ce chiffre n'est pas une certification du SaaS et ne doit pas être repris comme score actuel sans réaudit de chaque capacité sur l'application déployée. Le seuil 65/100 est une cible de couverture fonctionnelle, pas une affirmation de qualité équivalente.

Une capacité ne gagne des points que si elle satisfait les critères suivants :
1. interaction réellement disponible dans l'interface ;
2. traitement métier fonctionnel, avec gestion des erreurs ;
3. persistance adaptée (cloud pour les données d'équipe, local explicitement identifié sinon) ;
4. tests automatisés pertinents ;
5. vérification utilisateur ou preuve de bout en bout sur Preview ;
6. limites clairement affichées.

## Référence concurrentielle

Les pages officielles de Faceless.video consultées le 2 janvier 2027 décrivent :
- un catalogue de 14 formats/outils : UGC, podcast clips, musique, AI influencer, text-to-video, stories, memes et POV ;
- un flux script → narration IA → visuels associés → captions ;
- des séries récurrentes avec génération et publication planifiées ;
- des connexions de réseaux sociaux et auto-publication ;
- une bibliothèque de voix et de styles, et des contrôles d'édition avant publication.

Sources publiques :
- https://faceless.video/tools
- https://faceless.video/tools/text-to-video
- https://app.faceless.video/mcp
- https://faceless.so/convert/script-to-video

Les fonctionnalités annoncées par Faceless sont prises comme référence de périmètre, pas comme preuve de qualité comparative. Les chiffres commerciaux, crédits et performances publicitaires ne sont pas utilisés pour noter Clipo.

## Capacités Clipo déjà présentes dans la branche (à ne pas confondre avec disponibilité production)

| Domaine | État observé dans le code / architecture | Limite à conserver dans le score |
|---|---|---|
| Brief de production | Formulaire structuré, projets, audience, format, durée, sources et CTA | Pas de génération autonome complète de brief |
| Recherche éditoriale | Récupération de pages HTTPS autorisées, snapshots et affirmations liées à une URL | Pas de fact-checking autonome |
| Script | Construction déterministe à partir d'affirmations vérifiées et de structures de narration | Pas d'agent LLM de réécriture conversationnelle |
| Storyboard | Scènes éditables, ordre, durée, intention visuelle et transition | Pas de vraie timeline multipiste |
| Sous-titres | Import/export SRT/VTT ; sous-titres intégrés dans le moteur long | Pas d'éditeur de timing au mot ni de catalogue de styles |
| Audio | Préécoute et mixage d'une piste musicale pour le rendu court | Musique personnalisée non prise en charge en long format |
| Rendu court/long | Workflows et APIs de dispatch, statut et transfert MP4 privé implémentés sur la branche | Secret GitHub absent sur Preview ; transfert MP4 réel non validé de bout en bout |
| Bibliothèque | Upload privé cloud et IndexedDB local, filtres et prévisualisation | Droits, provenance et réutilisation avancée à compléter |
| Séries | Planification récurrente locale et export ICS | Pas de génération automatique, calendrier cloud ou publication automatique |
| Distribution | Checklist de validation et préparation de packages | OAuth et publication native non activés |
| Comptes | Authentification et workspace cloud de base | Invitations, rôles UI et gestion multi-workspace non terminés |

## Chantiers pour dépasser durablement le seuil 68

### P0 — Éditeur de production réellement utilisable
- Timeline visuelle avec pistes séparées : vidéo/scènes, voix, musique et sous-titres.
- Déplacement des scènes et clips, réglage des points d'entrée/sortie, split et suppression.
- Undo/redo, autosave avec indicateur d'état, raccourcis clavier et reprise après rechargement.
- Aperçu synchronisé avec le curseur de lecture.
- Contrôles de durée et de chevauchement, sans prétendre que le rendu est disponible si le renderer est indisponible.

**Acceptation :** tests de modèle de timeline, tests d'interaction, sauvegarde/rechargement, export d'un manifeste déterministe et contrôle sur mobile et desktop.

### P1 — Bibliothèque et cohérence des projets
- Métadonnées média : durée, dimensions, codec, taille, empreinte SHA-256 lorsque le navigateur ou le serveur peut la calculer.
- Affectation explicite à un projet, favoris, recherche et détection de doublons.
- Champs provenance, droits d'utilisation et statut de validation.
- Suppression cohérente des métadonnées et objets de stockage, avec traitement des suppressions partielles.

**Acceptation :** upload/preview/suppression cloud testés avec RLS ; les médias locaux restent clairement signalés comme locaux.

### P2 — Séries éditoriales et réutilisation
- Modèles de projet et de série réutilisables (identité visuelle, voix, format, CTA, règles).
- Duplication d'une vidéo avec choix explicite des scènes, médias et sources à conserver.
- Génération d'épisodes en brouillons à partir d'une série, avec validation humaine obligatoire.
- Calendrier cloud par workspace et export ICS conservé.

**Acceptation :** aucun rendu ou post n'est lancé sans confirmation ; historique des épisodes et anti-doublons persistants.

### P3 — Collaboration et distribution
- Invitations par email, rôles owner/admin/editor/viewer et révocation.
- Contrôle d'accès serveur et tests RLS par rôle ; journal d'audit.
- OAuth plateforme et publication privée/test avant toute publication publique.
- Quotas et suivi d'utilisation par workspace.

**Acceptation :** tests d'isolation entre deux utilisateurs et deux workspaces ; aucun secret privilégié dans le navigateur.

## Dépendance de rendu — solution de repli sûre

Le secret `CLIPO_GITHUB_TOKEN` ne peut pas être remplacé par une URL publique qui déclencherait GitHub Actions sans authentification : ce serait une faille d'exécution arbitraire et d'épuisement des quotas.

Options sûres :
1. **Voie normale (recommandée)** : GitHub App dédiée, permissions minimales sur le seul dépôt et jeton d'installation éphémère généré côté serveur. La clé privée de l'application reste un secret Vercel ; elle ne doit jamais être envoyée au navigateur.
2. **Voie temporaire sans secret Vercel** : export d'un manifeste de rendu, déclenchement manuel du workflow `workflow_dispatch` depuis GitHub, puis récupération de l'artefact privé. Cela dépanne un test ponctuel mais ne constitue pas un SaaS autonome.
3. **Voie locale** : conserver l'export du brief et le package de préparation ; ne pas présenter un WebM/aperçu navigateur comme MP4 final validé.

La voie 1 exige tout de même un secret initial confié par le propriétaire du dépôt. Aucune architecture sérieuse ne peut créer un droit GitHub privilégié à partir de la seule clé publique Supabase.

## Définition du seuil de référence 68/100 et de progression

Le score est calculé avec cette grille fixe (100 points) :

| Domaine | Poids |
|---|---:|
| Brief, recherche, script et storyboard initial | 15 |
| Rendu vidéo et chaîne de génération | 15 |
| Édition : timeline, découpe, pistes, aperçu, undo/redo | 20 |
| Voix, visuels, sous-titres et audio | 15 |
| Bibliothèque média et intégrité des assets | 10 |
| Projets, séries et automatisation éditoriale | 10 |
| Comptes, workspaces et collaboration | 5 |
| Publication et distribution multi-plateforme | 5 |
| Fiabilité, sécurité et expérience multi-appareil | 5 |
| **Total** | **100** |

Chaque sous-capacité reçoit un niveau : 0 = absente ; 0,25 = prototype local ; 0,5 = fonctionnelle mais limitée ; 0,75 = persistée et testée ; 1 = vérifiée de bout en bout sur Preview. Les poids sont répartis à parts égales entre les sous-capacités définies dans chaque domaine lors de l'audit. Les fonctions annoncées mais non livrées ne reçoivent aucun point.

Les éléments non implémentés ou non vérifiés valent zéro dans leur sous-capacité. Une capacité partielle reçoit uniquement le crédit correspondant à ses critères passés. Le niveau 68 est conservé comme baseline déclarée ; toute hausse officielle est confirmée après audit sur Preview avec preuves et tests. Le rendu cloud ne sera pas crédité tant qu'un MP4 réel n'aura pas été téléchargé et contrôlé (décodage complet, image, audio, durée, dimensions, codec et empreinte). Le score historique 57/100 n'est pas automatiquement transposable à cette grille : il faut d'abord reconstituer son détail.


## Refonte produit globale — chantier UI/UX actif

La refonte visuelle de Clipo Studio est engagée dans `index.html` sans remplacer les workflows métier existants :
- nouvelle direction artistique sombre, sobre et premium, avec contraste renforcé et accent sauge ;
- navigation latérale, barre supérieure, cartes, formulaires, tableaux et composants d'état harmonisés ;
- nouveau hero de tableau de bord présentant le flux brief → storyboard → export contrôlé ;
- mise en page adaptative desktop/mobile, réduction des animations selon la préférence système ;
- dock de navigation mobile à quatre destinations (Accueil, Créer, Studio, Médias), avec état actif synchronisé avec la navigation latérale ;
- conservation des identifiants DOM et des gestionnaires existants pour ne pas casser l'authentification, les projets, le studio, les médias et les exports.

**Acceptation UI :** tests unitaires de structure, test Chromium desktop/mobile, absence de débordement horizontal sur mobile, vérification des actions principales, et Preview Vercel sur le commit exact. Cette refonte ne donne aucun point de parité fonctionnelle à elle seule : elle améliore l'expérience produit et la qualité d'usage, pas les capacités de génération concurrentielles.

## Ordre d'exécution retenu

1. Éditeur : timeline et modèle d'édition persistable.
2. Bibliothèque : métadonnées, droits et intégrité des médias.
3. Séries : modèles réutilisables et duplication contrôlée.
4. Collaboration : invitations et rôles.
5. Rendu : GitHub App, puis MP4 réel vérifié.
6. Distribution : OAuth et publication après approbation explicite.

Ne pas fusionner dans la branche de production tant que les tests, les contrôles RLS, le parcours d'inscription et un rendu MP4 réel ne sont pas validés.


## Édition des sous-titres temporisés — première livraison

Le Studio accepte désormais l'import SRT et WebVTT, valide les timecodes et convertit les cues acceptés en SRT normalisé. Les cues sont éditables individuellement :
- modification du début et de la fin en millisecondes ;
- édition du texte, ajout et suppression d'un cue ;
- rejet des cues dont le timecode est invalide ou dont la fin ne suit pas le début ;
- export SRT et inclusion du SRT édité dans le brief de rendu.

**Limites explicites :** l'éditeur n'offre pas encore de synchronisation de lecture avec une prévisualisation vidéo, de déplacement visuel des cues sur une règle temporelle, ni de contrôle de chevauchement entre cues. Ces éléments restent nécessaires avant d'attribuer le niveau end-to-end au sous-système sous-titres.


### Mise à jour — visualisation des cues dans la timeline

La piste SOUS-TITRES affiche maintenant chaque cue à sa position temporelle, calculée depuis ses timecodes de début et de fin par rapport à la durée estimée de la vidéo. La visualisation est rafraîchie après import, modification, ajout ou suppression d'un cue.

Cette livraison améliore la représentation temporelle mais ne fournit toujours pas le déplacement des cues à la souris, la lecture synchronisée, ni le contrôle des chevauchements. Elle ne constitue pas un éditeur vidéo multipiste complet.


Un clic sur un cue dans la piste positionne également le repère de lecture sur son début et ouvre le champ de timecode correspondant dans l'éditeur.

### Interaction de déplacement des cues SRT

Les cues de la piste SOUS-TITRES sont maintenant déplaçables par glisser-déposer. Le déplacement recalcule le timecode de début à partir de la position horizontale sur la piste, conserve la durée du cue, borne le déplacement à la durée estimée de la vidéo, puis enregistre le SRT et actualise l'éditeur. Le navigateur vérifie la persistance du nouveau timecode après le drop.

Cette interaction ne fournit pas encore le redimensionnement de la durée du cue, les poignées de trim, le snapping, le diagnostic de chevauchement ni une lecture synchronisée. Les pistes vidéo et voix restent pour l'instant un séquencement de scènes, pas des clips indépendants.
