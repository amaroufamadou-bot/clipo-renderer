# CLIPO Studio — dashboard de production

## Objectif

CLIPO Studio réunit les trois projets indépendants du portefeuille dans une interface de suivi et de revue : Wealth Factory, Ranked Arena et Léo & Mia. Les identités visuelles, personnages, scripts, voix et assets restent strictement séparés.

## Fonctions de la version de prévisualisation

- **Projets** : accès direct aux trois dépôts et à leurs workflows GitHub Actions.
- **État des workflows** : lecture des dernières exécutions publiques via l'API GitHub REST, sans jeton ni secret dans le navigateur.
- **Bibliothèque locale** : import de MP4/M4V/MOV/WebM, SRT/VTT et rapports JSON dans IndexedDB.
- **Affectation des médias** : chaque fichier importé peut être réaffecté à Wealth Factory, Ranked Arena ou Léo & Mia ; les vues récentes et les compteurs se mettent à jour, avec retour arrière si la sauvegarde échoue.
- **Lecteur vidéo** : lecture réelle du fichier importé, métadonnées de durée et affichage des sous-titres synchronisés pendant la lecture.
- **Revue** : notes locales, repères horodatés éditables et réorganisation des repères par glisser-déposer.
- **Contrôle qualité** : checklist humaine persistée localement. Les coches ne sont jamais présentées comme une approbation automatique.
- **Exports de revue** : téléchargement d'un compte-rendu texte avec les notes et les repères.
- **Schéma de workspace versionné** : migration automatique des anciens états vers le schéma v3, validation des données locales et repli sûr sur un état vierge si une sauvegarde provient d'une version future incompatible.

## Utilisation

1. Ouvrir le tableau de bord CLIPO Studio.
2. Choisir le projet dans la page Projets.
3. Lancer son workflow depuis le lien GitHub Actions. Le lancement et les paramètres sont confirmés sur GitHub.
4. Télécharger l'artefact du workflow, puis importer le MP4 et son SRT/VTT dans CLIPO Studio.
5. Lire le rendu, vérifier la synchronisation, noter les défauts et cocher la checklist uniquement après contrôle réel.

## Données et sécurité

- Les médias importés sont conservés dans IndexedDB du navigateur courant.
- Les notes, repères et coches de contrôle sont conservés dans localStorage.
- Aucun média n'est téléversé vers un serveur par cette version.
- Aucun jeton GitHub, jeton Vercel ou identifiant OAuth n'est embarqué dans le code client.
- Le tableau de bord ne lance pas de génération silencieuse et ne publie rien sur YouTube.
- Les statuts GitHub utilisent uniquement les informations publiques des dépôts publics ; les erreurs de lecture sont affichées comme indisponibles, jamais comme succès.

## Limites explicites

Cette version est un workspace navigateur local hébergé en prévisualisation, pas encore un SaaS multi-utilisateur. Elle ne fournit pas encore :
- authentification CLIPO et comptes utilisateurs ;
- stockage cloud des médias et synchronisation multi-appareils ;
- véritable timeline multipiste avec découpage/rendu vidéo ;
- déclenchement sécurisé des workflows depuis l'interface ;
- édition IA conversationnelle et génération de scripts par LLM ;
- publication ou programmation sur les plateformes.

Ces fonctions restent des chantiers distincts. Ne pas augmenter le score de parité Faceless.so pour une fonction seulement documentée.

## Cible de parité

Le score portefeuille demeure **57/100** jusqu'à validation d'une capacité supplémentaire par le code, les tests, un artefact fonctionnel et une revue humaine. Le prochain objectif est **65/100**. Le prototype de dashboard n'ajoute pas encore de points à lui seul : il doit être testé dans le navigateur et son dernier commit doit être déployé avant toute réévaluation.
