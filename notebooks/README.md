# Test Wan 2.1 gratuitement dans Google Colab

Ouvrir directement le notebook :
https://colab.research.google.com/github/amaroufamadou-bot/clipo-renderer/blob/feature/wan21-colab-test/notebooks/wan21_colab_test.ipynb

## Procédure
1. Ouvrir le notebook dans Google Colab.
2. Dans **Exécution → Modifier le type d'exécution**, choisir **GPU**.
3. Exécuter les cellules dans l'ordre.
4. À la fin, lire puis télécharger `wan21_test.mp4`.

Le notebook utilise Wan 2.1 T2V 1.3B via Diffusers. Il produit un plan de test court sans clé API ni service payant. L'accès au GPU gratuit de Colab est soumis aux quotas et à la disponibilité de Google.

## Ce que ce test valide
- génération d'un plan vidéo IA plutôt qu'une animation procédurale en diapositives ;
- mouvement, caméra, détails et qualité visuelle ;
- capacité à représenter le personnage décrit dans le guide de marque.

**Attention :** la version T2V ne verrouille pas l'identité du personnage. Ne remplacez pas le moteur de production tant que le MP4 n'a pas été inspecté. Si la qualité est bonne, la suite consiste à générer plusieurs plans, puis à les assembler avec le pipeline FFmpeg existant (voix, musique, sous-titres et format vertical).
