# Résultats du pilote — matrice et fiches factuelles Python

## Conclusion courte

**La matrice 8 × 8 est faisable comme représentation interne de Python.** En revanche, transmettre au LLM une matrice numérique brute n'a pas amélioré sa compréhension dans ce pilote : Qwen a souvent confondu les pièces, les couleurs ou les cases, et trois réponses sur dix ont atteint la limite de génération en répétant la matrice.

La piste la plus prometteuse est différente : Python lit la matrice, calcule des **faits vérifiés sur la position et les coups candidats**, puis les présente au LLM sous forme de fiches courtes en langage naturel. Sur le cas `Qg7#` contre `Qf7`, cette présentation a produit deux explications correctes sur deux : `Qg7#` gagne par mat, `Qf7` est un pat et la partie est nulle. Ce résultat est encourageant mais très limité : sur l'explication de `Qg7#` seule, Qwen a encore inventé des cases et des règles, même avec les conséquences vérifiées sous les yeux.

**Donc : oui à la matrice comme support de calcul Python ; non à la matrice numérique brute comme langage principal du LLM.** Le LLM peut rester le rédacteur conversationnel, mais ses affirmations échiquéennes doivent être contrôlées.

## Ce qui a réellement été exécuté

- Projet vérifié : `C:\Users\mouad\Documents\ChatGPT\Chess pfa\test`.
- Aucun fichier source ou comportement de production modifié. Les scripts et sorties de ce pilote sont isolés sous `test/experiments/matrix_views_pilot/`.
- Ollama a été appelé directement à `http://127.0.0.1:11434/api/chat`, modèle `qwen2.5:3b`. Aucun fournisseur de secours n'a été utilisé.
- Paramètres des séries finales : température 0,2 ; top-p 0,9 ; contexte 4096 ; sortie maximale 400 tokens ; deux graines/répétitions par condition.
- Les FEN et sorties Stockfish 19 profondeur 14 viennent du fichier de résultats TEST 14 conservé dans le projet. Stockfish n'a pas été relancé pour ce pilote ; les réponses moteur ont été reprises comme données de référence archivées. `python-chess` a été exécuté dans le venv du projet pour recalculer les faits de position et les conséquences de coups.
- 40 appels contrôlés : cinq cas, quatre représentations, deux répétitions. Les données Stockfish et la question étaient identiques entre représentations ; la description de la position variait.
- 16 appels ciblés : deux cas tactiques, trois formes de données enrichies par les conséquences Python, puis deux répétitions ; quatre appels additionnels ont testé une consigne courte.
- Une première série exploratoire à 220 tokens et 12 appels ciblés exploratoires sont également conservés, mais ne servent pas à la notation principale. La série contrôlée à 400 tokens a encore eu trois sorties de matrice numérique tronquées sur dix.

## Références vérifiées par Python

- **Caro-Kann (`V1_CARO`)** : `e5` est la recommandation de la trace Stockfish archivée ; score +34 centipions du point de vue blanc ; variante principale archivée et légale au rejeu.
- **Espagnole (`V2_ESPAGNOLE`)** : `Re1` est la recommandation archivée ; score +43 centipions blanc ; variante archivée.
- **Mat (`V3_MAT`)** : la position contient roi blanc f6, dame blanche g6, roi noir h8 ; `Qg7#` est légal et termine la partie par mat pour les Blancs.
- **Mat ou pat (`V4_MAT_OU_PAT`)** : depuis la même position, `Qg7#` est mat ; `Qf7` est légal mais ne donne pas échec, laisse zéro coup légal aux Noirs et termine par pat (nulle).
- **Après 1.e4 (`V5_E4_ECHEC`)** : les Noirs ont le trait et leur roi n'est pas en échec.

Les analyses Stockfish des deux premiers cas étaient une ligne principale, pas une preuve que chaque coup est forcé.

## Résultats observés

### Ouverture et variante Stockfish

- Les huit réponses par cas ont repris le meilleur coup enregistré : `e5` en V1 et `Re1` en V2.
- 14 réponses sur 16 ont préservé l'ordre des coups SAN de la variante ; deux ont changé des coups. Plusieurs réponses ont numéroté chaque demi-coup comme s'il s'agissait d'un numéro de coup complet.
- La présence des faits Python ou de la matrice n'a pas supprimé les justifications vagues. Exemples observés : « écraser la défense noire », « menacer le roi noir » ou des descriptions de contrôle de lignes sans démonstration correspondante dans les données.
- Une réponse a nommé `Re1` comme un déplacement de dame. Le coup SAN était exact, son interprétation de pièce ne l'était pas.

### Explication tactique et distinction mat/pat

- Sur les huit réponses contrôlées de V3, aucune n'a donné une explication entièrement fidèle : Qwen a notamment parlé de capturer le roi, déplacé la dame depuis une mauvaise case ou attribué le mauvais roi au mat.
- Sur les huit réponses contrôlées de V4, aucune n'a clairement expliqué que `Qf7` est un pat et donc une nulle. Le modèle a répondu que la partie continuait, a émis des hypothèses, ou a donné une description erronée des pièces.
- Ajouter le résultat calculé de `Qg7` et `Qf7` en JSON n'a pas suffi : le modèle l'a parfois ignoré ou paraphrasé de façon contradictoire.
- Ajouter ces conséquences dans une fiche textuelle courte a donné deux réponses correctes sur deux pour V4. En revanche, pour V3, les deux réponses ont encore introduit de fausses cases ou l'idée illégale de capturer le roi.
- La consigne de deux phrases a gardé les réponses courtes. V4 reste correct deux fois sur deux ; V3 conserve des erreurs de détail dans les deux réponses. Réduire la longueur limite le volume d'hallucinations mais ne garantit pas leur absence.

### Question simple sur l'échec après 1.e4

- La réponse FEN seule a conclu correctement que les Noirs ne sont pas en échec dans les deux répétitions, mais a ajouté des affirmations inutiles ou erronées.
- La matrice brute n'a fourni aucune réponse complète dans les deux répétitions à 400 tokens : le modèle a recopié la matrice, inventé des pièces et atteint la limite de génération.
- Les faits Python seuls ont produit une fausse abstention ou une réponse incertaine malgré `is_check=false` dans les données.
- Matrice et faits combinés ont donné la conclusion « pas échec » deux fois, mais avec des explications qui confondent échec et mat ou attribuent mal les menaces.

## Ce que cela démontre — et ne démontre pas

Le pilote confirme la faisabilité technique suivante : **un échiquier matriciel peut être l'état de référence de Python ; Python peut recalculer les coups légaux et les résultats après un coup ; le LLM peut recevoir une fiche de conséquences et en faire une explication.** Cette chaîne n'exige pas que le modèle comprenne un UCI brut ou qu'il interprète seul des codes numériques.

Le pilote ne démontre pas que cette solution élimine les hallucinations, ni qu'elle améliore toutes les catégories de questions. Le bon résultat sur V4 est deux répétitions sur un seul motif. Qwen 2.5 3B a ignoré des faits explicites dans le cas V3. Les explications stratégiques n'ont pas été évaluées par un corpus expert ; les résultats Stockfish n'ont pas été recalculés pendant l'essai ; les autres modèles Ollama, NVIDIA, RAG, l'interface et la mémoire conversationnelle n'ont pas été testés ici.

## Architecture recommandée pour un prototype ultérieur — non implémentée

1. Garder la matrice dans Python avec un code distinct pour chaque pièce/couleur. Garder la valeur matérielle dans un champ séparé.
2. Conserver à côté de la matrice les métadonnées d'état indispensables : trait, roques, prise en passant, compteurs et historique.
3. Pour chaque question, extraire les coups concernés et recalculer leur légalité, l'état du roi après le coup, les réponses légales, mat/pat, prises et changements matériels.
4. Envoyer au LLM une fiche courte en langage naturel comprenant les faits pertinents, leur source et les limites de l'analyse. Ne pas lui demander de déduire le résultat d'un JSON volumineux ou d'une matrice brute.
5. Laisser le LLM adapter le vocabulaire et la pédagogie à la question et à l'historique, puis vérifier les affirmations concrètes de sa réponse contre les faits calculés.
6. Si la vérification échoue, tenter une reformulation ciblée ; si elle échoue encore, expliquer précisément ce qui est vérifié et ce qui ne l'est pas, plutôt que substituer une réponse générique.

## Fichiers de preuve

- `run_matrix_views_pilot.py` : générateur du test contrôlé.
- `run_move_effects_pilot.py` : calcul des effets et test des fiches de coups.
- `generations_controlled_400.jsonl` : 40 payloads et réponses brutes du test contrôlé.
- `move_effect_generations_400.jsonl` : 16 payloads et réponses brutes du test des conséquences.
- `generations_controlled.jsonl` et `move_effect_generations.jsonl` : essais exploratoires à limite plus basse, conservés mais exclus de la notation principale.
- `run_status_controlled_400.json` et `move_effect_run_status_400.json` : paramètres et état d'exécution.
