# Wealth Factory — intégration des sprites HD

Le moteur privilégie automatiquement ces trois fichiers, puis revient aux anciens sprites si un fichier HD manque :

- `student-hustler-standing-hd.webp`
- `student-hustler-pointing-hd.webp`
- `student-hustler-presenting-hd.webp`

## Dépôt des fichiers

Dans GitHub, ouvrir le dossier `assets/`, choisir **Add file → Upload files**, déposer les trois fichiers ci-dessus dans ce dossier et valider le commit sur la branche `wealth-factory-english`.

Le workflow `Clipo batch production` surveille `assets/*.webp` : le commit déclenchera automatiquement un rendu. Les anciennes vidéos publiées ne sont pas supprimées ; chaque rendu est publié sous un nouveau tag de release.

Dimensions attendues : hauteur proche de 941 px, transparence conservée. Ne pas redimensionner ni recadrer les fichiers.
