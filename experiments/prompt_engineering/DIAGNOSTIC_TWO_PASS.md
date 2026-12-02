# Diagnostic préalable de E

Lecture complète de `RESULTATS_COMPARATIFS.md`, des huit textes reçus dans `results/integration_2026-11-19/runs/`, des exemples, du sélecteur, du transport, des statistiques et du validateur de production.

## Faits démontrés

- S02-C et S02-D affirment que le cavalier en f3 contrôle e4 et d5. Python-chess réfute ces deux relations.
- S02-D évoque un cavalier noir en c6 alors que le contexte après e4 e5 place ce cavalier en b8. Son trajet de roque inverse les destinations du roi et de la tour.
- S02-C classe les fous et cavaliers dans les pièces lourdes. Ce sont des pièces mineures.
- A, B, C et D ouvrent S02 par une formule voisine de « C’est une excellente question ».
- Les quatre réponses S18 utilisent une image du cœur, du centre ou de la circulation. Cette image existe en A et ne peut pas être attribuée aux seuls exemples.
- C et D reçoivent `move_nf3`, dont la bonne réponse décrit correctement l’attaque sur e5. D reçoit aussi `compare_knights`, qui distingue correctement l’attaque sur e5 et la défense de e4 par deux cavaliers différents.

## Distinctions de diagnostic

La confusion entre les fonctions des deux cavaliers est une hypothèse de contamination par les exemples. Un seul texte par cellule ne démontre pas cette causalité. Le fait incorrect est démontré, son origine exacte reste incertaine.

Le contexte de S02 est légal et ses variantes ont été vérifiées. Il contient le FEN et le développement envisagé. Les affirmations erronées ne sont donc pas des vérités du FEN à corriger dans les données.

Le sélecteur D choisit plusieurs exemples très proches sur le développement et le centre. Cette redondance est observable. Elle peut favoriser la copie d’un détail, mais son effet causal reste à mesurer.

Le validateur de production peut signaler une ligne d’historique dont la racine n’est pas jointe aux preuves, et son contrôle géométrique ne couvre pas toutes les listes telles que « contrôle les cases e4 et d5 ». Ces limites motivent un contrôle expérimental supplémentaire et indépendant.

Les erreurs Ollama précèdent toute génération. Le diagnostic réseau du laboratoire doit donc être conservé séparément des mesures pédagogiques. Les fichiers de résultats antérieurs et les preuves figées sont protégés par une empreinte dédiée.
