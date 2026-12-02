# Classification des coups en direct

## Audit et intégration

Dans le prototype, `POST /api/move` validait et renvoyait le coup avant le rafraîchissement de l’analyse continue. L’historique était reconstruit à chaque coup et ne proposait aucun emplacement pour un résultat asynchrone. Le nouveau parcours garde la validation du coup en premier. Il met ensuite sa classification en file sans attendre Stockfish pour rendre la main au joueur.

Le service UCI existant traite les demandes de classification, d’analyse continue et de coaching. L’analyse continue conserve sa route et son budget. La classification compare deux recherches à la même profondeur depuis la **position avant le coup**. La seconde impose le coup joué, sauf si ce dernier est déjà le premier choix. Les recherches libres exactes sont mises en cache par profondeur, FEN initial et historique UCI. Une analyse en direct passée à la profondeur demandée peut ainsi servir de référence.

Chaque recherche de classification est limitée à trois secondes. Si la profondeur demandée n’est pas atteinte avec un score exact, le coup reste sans catégorie et l’historique indique l’erreur. Le partage du moteur peut retarder une demande d’analyse pendant une recherche en cours. L’échiquier et la validation des déplacements restent disponibles.

## Règles

**CPL** = max(0, score de référence − score du coup joué), converti du point de vue du camp au trait avant le coup. Les seuils configurés sont les bornes inclusives des six premières catégories.

| Catégorie | Symbole | Couleur | Score | CPL par défaut |
| --- | --- | --- | ---: | --- |
| Brillant | !! | `#1ABC9C` | +2 | Exception confirmée |
| Excellent | ! | `#2ECC71` | +1 | 0–10 |
| Très bon | ★ | `#7CB342` | +0,5 | 11–25 |
| Bon | ✓ | `#3498DB` | +0,2 | 26–50 |
| Correct | = | `#95A5A6` | 0 | 51–75 |
| Imprécision | ?! | `#F1C40F` | −0,5 | 76–125 |
| Erreur | ? | `#E67E22` | −1 | 126–200 |
| Gaffe | ?? | `#E74C3C` | −2 | 201 et plus |

Dans `.env`, réglez `MOVE_ANNOTATION_DEPTH` (15 par défaut, plage 1–22) et `MOVE_ANNOTATION_THRESHOLDS` (six entiers strictement croissants). Redémarrez le serveur pour les appliquer.

- **Brillant.** Le filtre recherche un premier choix qui offre une pièce majeure ou mineure par un coup calme. La pièce de départ doit être hors attaque, la prise doit être la réponse de la variante moteur et une perte matérielle doit encore subsister après cinq demi-coups. Stockfish doit conserver un score positif pour le camp qui sacrifie. Le filtre écarte aussi les coups forcés, roques, promotions, prises et échecs directs. Il peut laisser passer des sacrifices réels sans leur attribuer ce label. La confirmation est bornée par la ligne et la profondeur.
- **Mat.** Un mat joué est excellent. Les scores de mat sont comparés par camp gagnant et distance, sans conversion arbitraire en centipions. L’apparition d’un mat adverse où la référence n’en annonçait pas et la perte d’un mat favorable sont pénalisées. L’historique affiche alors « CPL non chiffré (mat) ».
- **Historique.** Chaque résultat est vérifié contre l’identifiant du coup, les FEN avant et après, la SAN et l’UCI. Le symbole reste sur le coup quand on navigue. Une nouvelle branche retire les entrées supprimées. Les annotations vivent avec l’historique de la page et disparaissent au rechargement, comme les coups du prototype. Le bilan Elo conserve ses propres seuils.

## Fichiers et vérifications

- `backend/move_annotation.py` calcule la classification. `backend/main.py` expose `POST /api/move-annotation`. `backend/stockfish_service.py` fournit l’analyse dédiée via le même moteur et le cache.
- `frontend/move-annotations.mjs` gère la file et vérifie l’identité. `frontend/move-notice.js` affiche la notification et la masque après 2,5 secondes. `frontend/app.js`, `index.html` et `style.css` intègrent la notification dans un espace fixe au-dessus de l’échiquier et rendent les détails dans l’historique.
- `tests/test_move_annotation.py` vérifie les seuils, couleurs, symboles, scores, sacrifices simulés, coups illégaux et moteur absent. Les essais réels couvrent le mat, le roque, la promotion, la prise en passant et la réutilisation d’une analyse continue.
- `tests/move-annotations.test.mjs` vérifie la file de coups rapides, le résultat périmé après changement de branche, les annotations réutilisées dans l’historique et le délai de disparition, avec un DOM et une horloge simulés. Cette suite ne mesure pas la fluidité du navigateur sur une partie longue.

Suite finale réussie avec **56 tests Python et 7 tests JavaScript**. Un essai API supplémentaire avec Stockfish à profondeur 15, avant ajout de la limite de trois secondes, a renvoyé `1. e4 !` (0 CPL), `1… e5 !` (0 CPL) et `2. f3 ?!` (114 CPL). Aucun parcours visuel en navigateur n’a été exécuté pour cette fonctionnalité.
