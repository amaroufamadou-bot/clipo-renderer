# Installer Clipo Studio

Clipo Studio est distribué comme une Progressive Web App (PWA). L'installation ajoute un raccourci sur l'écran d'accueil et ouvre l'application dans une fenêtre autonome.

## Android — Chrome ou Edge

1. Ouvre l'adresse HTTPS du déploiement Clipo dans Chrome ou Edge.
2. Appuie sur **Installer** dans la barre supérieure de Clipo si le navigateur propose l'installation.
3. Sinon, ouvre le menu ⋮ du navigateur et choisis **Installer l'application** ou **Ajouter à l'écran d'accueil**.
4. Confirme. L'icône Clipo apparaît dans le lanceur d'applications.

## iPhone / iPad — Safari

1. Ouvre l'adresse HTTPS dans Safari.
2. Appuie sur **Partager**.
3. Choisis **Sur l'écran d'accueil**, puis confirme.
4. Ouvre Clipo depuis la nouvelle icône.

iOS ne déclenche pas toujours le dialogue d'installation web standard ; le bouton Clipo affiche donc les instructions adaptées.

## Ordinateur

Dans Chrome ou Edge, utilise le bouton **Installer** de Clipo ou l'icône d'installation située dans la barre d'adresse.

## Hors connexion et synchronisation

- L'interface principale et les ressources du shell sont mises en cache pour permettre une réouverture hors connexion après une première visite réussie.
- Les appels API, la connexion, la synchronisation cloud et les rendus vidéo nécessitent une connexion Internet.
- Les données locales restent sur le navigateur/appareil concerné. Pour retrouver les projets sur plusieurs appareils, connecte-toi au même compte Clipo et vérifie l'état de synchronisation cloud.
- Une mise à jour du site remplace le cache de l'ancienne version lors de l'activation du nouveau service worker.

## Limites de cette version

L'installation PWA ne signifie pas que toutes les fonctions SaaS sont déjà activées. Le rendu cloud dépend de la configuration du secret serveur `CLIPO_GITHUB_TOKEN`. La facturation et la publication native sur les plateformes restent désactivées.
