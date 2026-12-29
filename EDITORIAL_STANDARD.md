# Wealth Factory — standard éditorial de production

Ce standard s'applique à chaque nouvelle vidéo financière produite avec Clipo. Il vise l'originalité, la valeur éducative, la fiabilité des informations et une expérience de visionnage utile. Il ne prédit pas l'éligibilité au Programme Partenaire YouTube.

## Contrôle automatisé avant rendu

Le pipeline doit bloquer le rendu si :
- le titre, l'accroche, la narration ou le CTA manque ;
- le dossier ne contient pas le nombre minimal de sources (2 pour un long format, 1 pour un Short) sous forme d'URL ;
- les sources n'ont pas été explicitement déclarées vérifiées par un humain ;
- les notes de recherche ou l'angle original sont absents ;
- le script ne respecte pas les contraintes minimales de format.

Le contrôle attribue ensuite le statut `review` si des améliorations éditoriales sont nécessaires. Un statut `review` n'empêche pas la génération, mais interdit de considérer la vidéo comme prête à publier.

## Exigences de fond

1. **Originalité** — angle identifiable, analyse ou démonstration propre ; ne pas recycler le même script avec un titre différent.
2. **Valeur ajoutée** — expliquer les mécanismes, montrer un cas concret, apporter des étapes applicables et préciser les limites.
3. **Exactitude** — vérifier les chiffres, dates, frais, règles fiscales et réglementaires à la date de production. Les sources doivent réellement soutenir les affirmations.
4. **Prudence financière** — ne jamais promettre un rendement, un enrichissement ou un résultat garanti. Expliquer les risques et les conditions pertinentes. Distinguer information générale et conseil personnalisé.
5. **Structure** — accroche spécifique, progression logique, explication, exemple chiffré, limites/risques, synthèse et CTA naturel.
6. **Narration** — phrases orales, rythme maîtrisé, aucune répétition artificielle ni remplissage.
7. **Visuels** — scènes pertinentes pour ce qui est dit, variations visuelles au fil des idées, animation et données lisibles ; éviter le diaporama d'images génériques.
8. **Audio** — narration intelligible et continue, musique discrète et autorisée, mixage contrôlé, aucun silence involontaire.
9. **Miniature et titre** — promesse exacte, lisibilité sur mobile, peu de mots, pas de sensationnalisme trompeur.
10. **Métadonnées** — description avec sources pertinentes, contexte et éventuelles mentions nécessaires.

## Contrôle humain obligatoire avant publication

- [ ] Les sources ont été ouvertes et chaque affirmation factuelle importante a été vérifiée.
- [ ] Les chiffres, dates, taux, frais, fiscalité et règles sont à jour.
- [ ] Le script apporte une vraie valeur et ne duplique pas une vidéo antérieure.
- [ ] Les visuels suivent le sens de la narration et ne forment pas un simple diaporama.
- [ ] La voix couvre toute la vidéo ; sous-titres synchronisés et relus.
- [ ] Musique, bruitages, images et polices ont des droits/licences compatibles ; crédits conservés.
- [ ] Miniature et titre sont lisibles, exacts et cohérents avec le contenu.
- [ ] Description, sources et chapitres sont présents lorsque pertinents.
- [ ] Les paramètres YouTube, dont la déclaration de contenu altéré/synthétique si elle est requise, ont été vérifiés.
- [ ] La vidéo est visionnée intégralement avant publication.

## Interprétation

- `blocked` : ne pas lancer le rendu ; compléter le dossier.
- `review` : le rendu peut être produit pour contrôle, mais corrections humaines nécessaires avant publication.
- `pass` : contrôles automatiques satisfaits ; la revue humaine avant publication reste obligatoire.

Le score interne est indicatif et ne représente aucun score officiel de YouTube. Aucune automatisation ne peut garantir la monétisation.
