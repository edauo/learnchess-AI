# Journal d’intégration — Parties et revue

TEST est la base de l’application. Les sources de LearnChess AI original ont servi uniquement de référence.

## Audit et décisions

- TEST rejouait le FEN initial et les coups UCI sur chaque requête. L’interface gardait l’historique dans l’onglet et la SQLite existante persistait déjà les bilans. Les routes historiques restent compatibles avec les clients qui transmettent une position seule.
- Dans A, la validation du demi-coup avant l’écriture, la reprise SQLite et PGN ainsi que l’adversaire UCI ont servi de référence. Dans TEST, ces fonctions utilisent les règles, les analyses, les annotations et les composants déjà présents. [Jeu de A](../../LearnChessAI/backend/app/games.py) · [Stockfish de A](../../LearnChessAI/backend/app/engine.py)
- L’adversaire utilise un processus UCI dédié, avec une recherche de 300 ms et `Skill Level` de 0 à 20 si l’option est disponible. Le moteur d’analyse et la profondeur d’annotation restent indépendants.
- La génération d’un coup moteur et son enregistrement sont deux opérations. Le navigateur annule la requête de proposition au changement de vue et ignore les résultats obsolètes. Le serveur contrôle une signature temporaire liée au coup, à la partie et à la révision, puis valide le coup et la révision dans une transaction. Une proposition seule ne change jamais les données.
- Revoir envoie le vrai préfixe UCI de la partie, même si celle-ci comporte des coups plus récents. Le coach reçoit aussi le demi-coup, le dernier UCI, le trait et la révision de la vue. La réponse garde ces coordonnées. Une navigation annule son affichage si le contexte a changé.

## Utilisation

Depuis `test`, dans PowerShell.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
```

1. Ouvrez [TEST](http://127.0.0.1:8765). Dans **Jouer**, sélectionnez **Stockfish**, votre camp et le niveau. Cliquez sur **Nouvelle partie**. Avec les Noirs, Stockfish ouvre automatiquement.
2. Chaque coup validé est sauvegardé. Dans **Historique**, utilisez **Reprendre** pour jouer à nouveau ou **Revoir** pour ouvrir la position initiale. La liste affiche dates, statut et résultat.
3. Dans **Revoir**, utilisez les quatre flèches ou sélectionnez un coup. L’analyse, le FEN et le coach suivent le demi-coup choisi. Pour vérifier une position intermédiaire, demandez « Pourquoi ce coup est-il une erreur ? » ou « Et si j’avais joué Cf5 ? ». Une variante évoquée au coach reste hypothétique.
4. Le PGN s’exporte depuis le panneau de l’échiquier. Collez un PGN dans **Historique** pour l’importer en consultation. Le bilan complet d’une partie terminée ou abandonnée est accessible en revue quel que soit le demi-coup affiché.
5. En jeu local sur une partie en cours, revenir en arrière puis jouer une autre ligne crée une partie séparée. La ligne de la partie originale reste sauvegardée. En mode Stockfish, reprenez au dernier coup avant de jouer.
6. La triple répétition et la règle des 50 coups sont réclamables au tour du camp concerné. Si un coup annoncé est nécessaire, l’interface demande son UCI, par exemple `g1f3`. Les règles automatiques, le mat et le pat sont reconnus par python-chess.

## API

| Route | Contrat |
|---|---|
| `GET /api/games?limit=30&offset=0` | Liste paginée ordonnée par dernière modification. |
| `POST /api/games` | Création depuis un FEN optionnel. `mode` vaut `local` ou `engine`, avec `player` et `level` pour Stockfish. |
| `GET /api/games/{id}?ply=0` | Position et annotations pour le demi-coup demandé, historique intégral pour navigation. Sans `ply`, renvoie la position la plus récente. |
| `POST /api/games/{id}/moves` | `revision`, `move` en UCI et, si utile, `from_ply` pour créer une autre ligne locale. Pour un coup moteur, joindre `proposal`. |
| `POST /api/games/{id}/engine` | `revision`. Renvoie une proposition signée pour ce contexte, sans enregistrer le coup. |
| `POST /api/games/{id}/resign`, `POST /api/games/{id}/claim-draw` | `revision`, avec UCI `intended` facultatif pour une nulle sur coup annoncé. |
| `GET /api/games/{id}/pgn`, `POST /api/games/import` | Export et import de la ligne principale d’une seule partie standard via `pgn`. |
| `POST /api/move-annotation` | Si `game_id` est fourni, vérifie que le préfixe, le FEN de départ et le coup existent dans la partie, puis conserve l’annotation par demi-coup. |
| `POST /api/performance` | Avec `game_id`, calcule le bilan depuis la partie terminée en base ou renvoie le bilan enregistré. Suivi via `GET /api/performance/{id}`. |
| `POST /api/coach` | Pour une partie sauvegardée, joindre `game_id`, `start`, `moves`, `ply`, `last_move`, `white`, `revision` et `historical=true` en revue. Le serveur vérifie le contexte et le préfixe. |

Une révision de partie périmée ou un préfixe incohérent renvoie HTTP 409. Un coup illégal ou un FEN invalide renvoie HTTP 422.

## Données et fichiers

- `data/games.sqlite3` contient `games` et `game_annotations`. Une partie conserve un identifiant stable, les dates UTC, le mode, le camp et le niveau, le FEN initial, les UCI ordonnés, le résultat, le statut, la cause de fin et la révision. Les annotations sont liées au couple partie/demi-coup et une copie de partie reprend les annotations déjà disponibles sur son préfixe.
- `data/performances.sqlite3` continue de contenir les métriques et les résultats du moteur d’origine. `games.performance_id` associe ce bilan à la partie. Pour sauvegarder toutes les données, conservez les deux bases. `GAMES_DB_PATH` et `PERFORMANCE_DB_PATH` permettent de les placer ailleurs.
- [Stockage](../backend/game_store.py) et [routes](../backend/game_routes.py) assurent les mutations et PGN. [Moteurs Stockfish](../backend/stockfish_service.py) sépare la recherche adversaire. [Application](../backend/main.py) rattache annotations, bilan et coach aux nouveaux identifiants. [Orchestrateur](../backend/coach_orchestrator.py) étend la reconnaissance des formulations historiques.
- [Interface](../frontend/index.html), [JavaScript](../frontend/app.js) et [CSS](../frontend/style.css) partagent le même échiquier dans Jouer et Revoir. Les [gardes de réponse](../frontend/position.mjs) incluent maintenant l’identité de la partie et le demi-coup pour le coach.
- Le fichier d’exemple de configuration laisse la clé OpenRouter vide. La clé effective reste dans le fichier privé `.env` ou dans l’environnement de lancement.

## Vérifications par jalon

| Jalon | Vérification |
|---|---|
| Sauvegardes et adversaire | Modes et camps, transmission UCI à chacun des 21 niveaux simulés, coups réels aux niveaux 0/10/20, mat du moteur, coups spéciaux, réclamation de nulle et conflit de révision pendant la réflexion. |
| Historique et revue | Deux instances successives sur les mêmes fichiers SQLite, reprise d’une partie et de ses annotations, retour au demi-coup initial, export/import PGN, branche locale indépendante et conservation du bilan. |
| Coach historique | Six questions de revue sur une position intermédiaire. Vérification du FEN, dernier UCI, trait, demi-coup et révision. Test JavaScript du rejet d’une réponse pour une autre partie ou un autre demi-coup. |
| Parcours navigateur | Edge en arrière-plan, serveur et bases temporaires, Stockfish réel. Partie avec les Noirs au niveau 12, coups automatiques et humains, annotation, reprise, abandon, bilan, revue, question au coach et export. |
| Non-régression | **68 tests Python et 8 tests JavaScript réussis.** Dépréciations signalées par Starlette et python-chess. |

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests
node --test tests/frontend.test.mjs tests/move-annotations.test.mjs
```

## Limites

- PGN importe la ligne principale en consultation. Le test couvre les coups, le FEN d’origine et les résultats. Les commentaires, variations secondaires et annotations de PGN sont hors de ce format de sauvegarde. Les annotations calculées par TEST restent en SQLite.
- Une annotation indisponible ou jamais calculée peut être absente en historique. Le bilan Elo reste une estimation par partie.
- Les parties de l’ancienne interface conservées uniquement dans un onglet ne peuvent être restaurées après sa fermeture. Les bilans déjà présents restent dans leur fichier d’origine.
- Les transports Ollama et OpenRouter sont couverts par des tests simulés. Le parcours navigateur utilise le coach local, sans génération distante.
