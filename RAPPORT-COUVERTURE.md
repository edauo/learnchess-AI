# Élargissement des connaissances du coach

La [matrice initiale](AUDIT-COUVERTURE.md) décrit le corpus avant modification. L’index lexical contient désormais 52 fiches et sept positions annotées. Les 16 nouvelles fiches traitent des lacunes relevées dans les neuf domaines. La fiche sur l’activité explique aussi comment repérer l’obstacle d’un fou et comparer rupture, manœuvre et échange.

Les exemples ajoutés sont rédigés pour le prototype. Les références existantes à Wikibooks, Chess Programming Wiki et Lichess sont conservées. Deux nouvelles fiches réutilisent les motifs des puzzles CC0 déjà présents dans le corpus. La nouvelle position du fou bloqué est un exemple original et sa ligne est rejouée à l’ingestion. [Wikibooks Chess](https://en.wikibooks.org/wiki/Chess) · [Chess Programming Wiki](https://www.chessprogramming.org/Evaluation) · [Lichess Open Database](https://database.lichess.org/)

## Comparaison de la recherche lexicale

Critère défini pour le jeu de référence. La fiche attendue doit arriver en première position. Pour le fou bloqué et la comparaison fou-cavalier, un deuxième document doit traiter respectivement des ruptures ou de l’activité. La question météo doit renvoyer zéro passage.

| Question | Premier passage avant | Premier passage après |
| --- | --- | --- |
| Mon fou ne sert à rien. | Exemple d’évaluation Lichess | Activité des pièces |
| Pourquoi cette pièce est-elle passive ? | Activité des pièces | Activité des pièces |
| Comment améliorer mon fou ? | Exemple d’évaluation Lichess | Activité des pièces |
| Mon fou est bloqué par mes pions. | Exemple d’évaluation Lichess | Activité des pièces |
| Pourquoi mon cavalier est-il meilleur que son fou ? | Fourchette | Bon fou, mauvais fou et cavalier |
| Quand un mauvais fou peut-il être utile ? | Exemple d’évaluation Lichess | Bon fou, mauvais fou et cavalier |
| Comment choisir des coups candidats ? | Principes échiquéens | Coups candidats et calcul |
| Comment attaquer une majorité avec une minorité ? | Promotion en finale | Majorités et attaque de minorité |
| Qu’est-ce que la triangulation ? | Aucun | Triangulation |
| Quel temps fait-il ? | Aucun | Aucun |

La fiche cible arrive première pour **1/9 avant et 9/9 après**. Les deux passages complémentaires ont été retrouvés. Sur les dix requêtes à chaud, la moyenne mesurée est passée de **0,515 ms à 0,684 ms** sur cette machine. Ce jeu est ciblé sur les lacunes du prototype. Il ne mesure pas la pertinence sur l’ensemble des sujets d’échecs.

## Application à la position

FEN de référence `2b1k3/8/4p3/3pP3/3P4/5N2/1P1P4/2B1K3 w - - 0 1`.

- Pour « Mon fou est bloqué par mes pions », le coach vérifie le fou c1, ses deux bloqueurs b2 et d2 et l’absence de coup légal du fou. Il teste une poussée légale qui ouvre une case et rappelle que la réponse adverse reste à analyser. Après `d3`, il ne cite plus d2 comme bloqueur.
- La relance « Comment ? » reprend le sujet de la pièce passive. En mode local, elle reprend le même diagnostic. La comparaison fou-cavalier expose les données des deux camps, les pions centraux et les avances obstruées. Le coach ne déduit pas un classement d’un compteur de mobilité.
- Pour « Quand un mauvais fou peut-il être utile ? », le repli local explique qu’un fou à mobilité réduite peut protéger des pions indispensables. Cette réponse utilise la section Limites de la fiche.

## Vérification et limites

Les faits de mobilité et la légalité sont vérifiés par `python-chess`. Les attaques géométriques incluent des cases que la pièce pourrait ne pas avoir le droit d’atteindre. Le moteur reste utilisé pour les recherches de coups et de variantes. Le nouveau parcours positionnel envoie le FEN et les passages au fournisseur choisi. Le modèle peut sélectionner et ordonner les preuves, et le serveur rend les affirmations positionnelles. Le test du fournisseur est simulé. Le gain de qualité de la génération réelle n’a pas été mesuré.

L’index lexical a été reconstruit. L’index vectoriel antérieur reste disponible mais le coach privilégie le lexical tant que le vectoriel n’a pas été actualisé. La reconstruction vectorielle nécessite un serveur Ollama et le modèle d’embeddings, indisponibles pendant cette intervention. Aucune nouvelle dépendance n’a été ajoutée.
