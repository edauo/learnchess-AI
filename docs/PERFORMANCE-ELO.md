# Performance Elo estimée par partie

Le panneau s’ouvre automatiquement à la fin d’une partie dans le prototype `test`. Le bouton **Abandonner** termine la partie pour le camp au trait après confirmation. Le panneau affiche la progression en demi-coups et les résultats pour les deux camps. En cas d’échec, il propose de réessayer.

## Calcul

Le serveur reconstruit la partie à partir du FEN initial et des coups UCI vérifiés. Pour chaque coup, il compare le score de la meilleure continuation avant le coup et le score de la position réellement obtenue après le coup. Les deux scores sont convertis du point de vue du joueur qui vient de jouer. La recherche de la position après un coup est réutilisée comme référence du coup suivant. Une nulle constatée sur l’échiquier vaut zéro centipion. Un abandon utilise l’évaluation de la dernière position jouée, sans inventer de coup ni imposer un score terminal.

- **CPL du coup** = max(0, score avant − score après).
- **ACPL** = moyenne des CPL exploitables du camp.
- **Accuracy** = moyenne des valeurs 100 × exp(−CPL / 100) du camp.
- **Classification** · bon coup sous 50 CPL, imprécision de 50 à 99, erreur de 100 à 199, gaffe à partir de 200.
- **Elo estimé** = 400 + 16 × Accuracy − 4 × ACPL − 60 × Gaffes, limité à [400, 3000], puis arrondi. Le calcul utilise les moyennes avant arrondi d’affichage. Avec cette formule et des éléments valides, le maximum atteignable est 2 000.

Quand l’un des deux scores est un score de mat, le coup est compté séparément et exclu du CPL, de l’accuracy et des classes d’erreurs. Un camp sans CPL exploitable affiche un tiret pour les trois estimations. Une analyse interrompue ne publie aucun résultat chiffré.

## Réglages et sauvegarde

La profondeur est de 15. Pour la changer, renseignez `PERFORMANCE_DEPTH` dans `.env` entre 1 et 22, puis redémarrez le serveur. Le bilan réutilise le chemin Stockfish du prototype, avec un processus séparé, un seul fil de calcul et une profondeur fixe. Une partie longue peut demander plusieurs minutes. Le prototype traite un bilan à la fois et accepte jusqu’à trois demandes en cours ou en attente.

Le prototype ne disposait pas de sauvegarde des parties. La base SQLite intégrée à Python, `test/data/performances.sqlite3`, enregistre ensemble le FEN initial, les coups, l’issue et les statistiques. La clé intègre la partie, la profondeur, la version de l’algorithme et l’identité du fichier moteur (chemin, taille et date de modification). Une demande identique réutilise le bilan, même après redémarrage. Ce stockage ne restaure pas automatiquement l’échiquier au rechargement de la page. Le prototype n’importe pas de PGN. Le bilan analyse l’historique joué depuis la position initiale ou chargée.

L’estimation est expérimentale et ne constitue pas un classement officiel. Les parties courtes et les séquences de mat peuvent fournir peu de coups exploitables. Les recherches avant et après le coup regardent à la même profondeur depuis deux racines différentes, ce qui peut créer un écart de score même lorsque le premier choix a été joué.

## Fichiers

- `backend/performance.py` contient les formules, l’analyse et la sauvegarde. `backend/main.py` fournit les routes de lancement et de progression.
- `frontend/performance.js`, `frontend/app.js`, `frontend/index.html` et `frontend/style.css` relient le panneau à la partie.
- `tests/test_performance.py` couvre les formules, les seuils, les deux perspectives, les scores de mat, l’absence de coups, un abandon, l’absence du moteur et le cache persistant. `.env.example`, `.gitignore` et `README.md` documentent les réglages et le stockage.

## Vérification

50 tests Python et 4 tests JavaScript exécutés avec succès. Les tests Python vérifient aussi deux calculs indépendants sur la même partie et la réutilisation du résultat en rouvrant l’application. Le test dans Edge avec Stockfish à profondeur 15 a vérifié le déclenchement automatique après un mat, l’affichage des deux estimations, la navigation arrière/avant et l’abandon sans coup.
