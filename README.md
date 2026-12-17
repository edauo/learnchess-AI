# LearnChess AI Mini

La refonte conversationnelle est disponible derrière `COACH_CONVERSATIONAL=1`
dans l’environnement du serveur. Elle reste désactivée par défaut pendant la
validation des fournisseurs et de la qualité pédagogique. Le parcours précédent
reste disponible avec `COACH_CONVERSATIONAL=0` après redémarrage.
Voir [le rapport de refonte](REFONTE_COACH_LLM_LIBRE.md) pour les résultats réels,
les limites et les commandes de vérification. Aucun changement de modèle ou de
clé API n’est requis pour basculer entre les deux parcours.

Application locale de jeu et de coaching échiquéen. Le dossier `test` se trouve à côté du projet LearnChess AI original. L’application peut aussi être déplacée et lancée seule en indiquant le chemin de Stockfish.

## Installation sous PowerShell

Depuis le dossier qui contient `LearnChessAI` et `test`, avec Python 3.11 à 3.14 et Stockfish disponibles.

```powershell
Set-Location .\test
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
```

Ouvrez [LearnChess AI Mini](http://127.0.0.1:8765). Si le port est déjà utilisé, choisissez-en un autre avec `--port`.

Dans **Jouer**, sélectionnez un adversaire, votre camp et le niveau Stockfish, puis cliquez sur **Nouvelle partie**. Dans **Historique**, choisissez **Reprendre** pour continuer une partie ou **Revoir** pour naviguer depuis sa position initiale. Le coach analyse le demi-coup affiché. La sauvegarde est automatique, et les PGN s’importent depuis l’historique.

Le [journal d’intégration](docs/JOURNAL_PARTIES_ET_REVUE.md) décrit les routes, la sauvegarde SQLite, la revue et les tests.

Si le dossier voisin contient `wheelhouse` avec des paquets compatibles avec votre version de Python, vous pouvez installer les dépendances hors ligne.

```powershell
.\.venv\Scripts\python.exe -m pip install --no-index --find-links ..\LearnChessAI\wheelhouse -r requirements.txt
```

Le backend utilise `STOCKFISH_PATH` s’il est renseigné, puis cherche `stockfish` sur le PATH, puis l’exécutable officiel présent dans le dossier voisin. Par défaut, le moteur utilise un thread, 32 Mo de table de hachage et cherche jusqu’à 17 demi-coups de profondeur ou environ 0,45 seconde par recherche. Les variables d’environnement priment sur `.env`. Redémarrez le serveur après un changement de configuration.

## Fournisseurs du coach

- **Analyse locale** utilise Stockfish, les règles d’échecs et des formulations prédéfinies. C’est le réglage par défaut.
- **Ollama** utilise un modèle local. Une fois Ollama installé, lancez `ollama serve` si nécessaire, puis `ollama pull qwen2.5:3b` dans un autre terminal. Vous pouvez choisir un autre modèle via `OLLAMA_MODEL` et une autre adresse via `OLLAMA_URL`. [API Ollama](https://docs.ollama.com/api/chat)
- **Modèle principal** résout `LLM_PROVIDER` côté serveur. Par défaut, Muse Ember 1.1 utilise OpenRouter. Configurez `OPENROUTER_API_KEY` et `OPENROUTER_MODEL=meta/muse-ember-1.1:free`. OpenRouter reçoit la question et les preuves utiles de la position. [Muse Ember 1.1](https://openrouter.ai/meta/muse-ember-1.1:free)
- **Gemini** est une alternative à sélectionner explicitement. Renseignez `GEMINI_API_KEY` et `GEMINI_MODEL` dans `.env` selon votre accès Google. [API Gemini](https://ai.google.dev/gemini-api/docs/openai)
- Le coach expose `latency_ms` pour la durée totale et `model` pour le modèle déclaré par le fournisseur lorsque sa réponse est utilisée. Les quotas et indisponibilités sont signalés dans le chat.

Si un fournisseur échoue, le chat indique la cause et propose **Réessayer** ou **Utiliser l’analyse locale**. Une vérification d’échiquier qui relève directement des règles peut être rendue en Analyse locale, avec le fournisseur demandé affiché.

Pour les questions générales sur les échecs, Ollama, OpenRouter ou Gemini répondent avec leurs connaissances, sans appel à Stockfish, avec recherche documentaire si une fiche pertinente existe. Le coach répond directement à quelques définitions et règles courantes, y compris en mode Analyse locale. Pour une question sur l’échiquier, le coach utilise la position validée côté serveur. Il vérifie directement le trait, la légalité et les mats en un, et appelle Stockfish pour les évaluations, les comparaisons de coups et les continuations tactiques. Une demande ambiguë sur la position peut entraîner une demande de précision. La qualité des réponses générales au-delà des règles intégrées dépend du modèle.

Les événements de diagnostic du coach apparaissent dans le terminal Uvicorn au niveau `info`. Voir [le rapport de diagnostic](DIAGNOSTIC-FOURNISSEURS.md) pour interpréter un repli et reproduire les essais.

Le [rapport du coach conversationnel](RAPPORT-COACH-INTENTIONS.md) compare cinq questions sur une même position et indique les analyses déclenchées.

## Base de connaissances

L’index fourni permet une recherche locale dans les fiches et les exemples de `knowledge/`. Le coach peut transmettre jusqu’à deux passages pertinents au modèle et afficher les références consultées. En mode Analyse locale, ou si le fournisseur échoue ou renvoie une réponse invalide, le coach peut afficher la définition et l’application d’une fiche pertinente en français. Une question peut être traitée même si l’index manque ou si la recherche est désactivée avec `RAG_ENABLED=0`.

Après modification des fiches, reconstruisez l’index depuis `test`.

```powershell
.\.venv\Scripts\python.exe -m rag.ingestion
```

Pour activer aussi la recherche vectorielle multilingue, lancez Ollama, installez le modèle d’embeddings, puis reconstruisez l’index. Le modèle d’embeddings est indépendant de celui choisi pour la conversation. Le téléchargement est d’environ 958 Mo. La recherche par mots-clés prend le relais si Ollama ou le modèle d’embeddings est indisponible. [Modèle Nomic Embed v2](https://ollama.com/library/nomic-embed-text-v2-moe)

```powershell
ollama pull nomic-embed-text-v2-moe
.\.venv\Scripts\python.exe -m rag.ingestion --dense
```

Définissez `RAG_DENSE=1` dans `.env`, puis redémarrez le prototype. L’index lexical et l’index vectoriel sont persistés séparément.

Après une mise à jour du corpus, reconstruisez d’abord l’index lexical puis l’index vectoriel. Le coach utilise le lexical si le vectoriel est plus ancien. La commande `--dense` réutilise les vecteurs des fiches inchangées lorsque le modèle est le même.

Les références documentaires éclairent les principes généraux. Les affirmations sur l’échiquier sont vérifiées par le moteur et les règles du jeu. Voir [le rapport RAG](RAPPORT-RAG.md) pour les sources et les mesures.

## Utilisation

Après un coup joué, la [classification en direct](docs/CLASSIFICATION-COUPS.md) apparaît brièvement au-dessus de l’échiquier. Le symbole reste dans l’historique avec les détails du coup.

Après une fin de partie ou un abandon, le panneau **Performance estimée de la partie** calcule le bilan des deux camps avec Stockfish et sauvegarde le résultat localement. Le [détail du calcul et de la sauvegarde](docs/PERFORMANCE-ELO.md) explique les limites et le réglage de profondeur.

Cliquez sur la pièce puis sur sa destination, ou faites-la glisser. Les flèches et les coups de l’historique permettent de revoir la partie. Jouer après un retour en arrière remplace la suite de l’historique à partir de cette position. Charger un FEN démarre un nouvel historique.

Stockfish analyse automatiquement la position affichée. Un score positif favorise les Blancs. Une évaluation de mat indique le camp gagnant et le nombre de coups avant le mat. La variante principale est la continuation calculée dans le budget configuré.

Essayez « Pourquoi h3 ? », « Pourquoi mon dernier coup est mauvais ? », « Que menace mon adversaire ? » ou « Pourquoi cette variante échoue : f3 e5 g4 ? » depuis la position initiale. Saisissez les coups en SAN internationale (`Nf3`, `O-O`, `e8=Q`) ou en UCI (`g1f3`). « Donne-moi un indice » active le guidage en mode automatique. « Donne-moi la réponse » demande la continuation complète, même en mode guidé.

Pour reproduire le test de **h3**, chargez `8/8/8/8/7p/1b6/2k4P/K7 w - - 0 1` puis demandez « Pourquoi h3 est-il le meilleur coup ? ». Dans cette position, `h3` est le seul coup légal.

## Architecture

- `main.py` reçoit le FEN initial, l’historique UCI et le numéro de révision. Le serveur reconstruit la position et vérifie chaque coup. L’historique SAN et le FEN courant sont dérivés de ce même échiquier.
- `stockfish_service.py` gère un processus UCI, une recherche à la fois. Le navigateur regroupe les changements rapides, demande une analyse asynchrone et accepte les résultats qui correspondent à la révision et au FEN affichés. Une recherche déjà lancée se termine dans son budget.
- `chess_analysis.py` rejoue les variantes et extrait les conséquences observables dans leurs premiers demi-coups. Le coach peut comparer le coup joué à la meilleure continuation calculée depuis la position avant ce coup.
- `coach_orchestrator.py` sélectionne l’analyse à partir de la question. `llm_service.py` demande au modèle de rédiger la réponse. `position_evidence.py` relie les preuves à leur position exacte et `response_validator.py` contrôle les citations et les affirmations concrètes avant affichage.

## Tests

Depuis `test`, avec Node.js 20 ou ultérieur pour les tests JavaScript.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
node --test tests/frontend.test.mjs
```

Les tests Python incluent des appels à Stockfish si l’exécutable est disponible. Pour sélectionner un moteur précis dans les tests, renseignez `$env:STOCKFISH_PATH` avant de les lancer.

## Limites et améliorations

- La recherche est relancée à chaque position stable. Un flux de résultats par profondeur permettrait d’afficher plus vite une première estimation puis de l’affiner.
- Le classement peut varier avec la profondeur et le temps alloué. Une recherche MultiPV à profondeur commune rendrait les comparaisons plus homogènes. Un écart de score seul ne démontre pas la cause d’une erreur.
- Les attaques sont géométriques. Une perte de matériel n’est décrite que dans la ligne rejouée. Les menaces adverses sont explorées en simulant le trait adverse lorsque le roi n’est pas en échec. Comparer les réponses à plusieurs défenses aiderait à déterminer si une menace peut être parée.
- La compréhension des questions repose sur des règles, la SAN internationale ou française et un rappel limité à la position en cours. Les indices des modèles sont filtrés pour éviter les divulgations. L’extension des faits structurés et des cas de coaching permettrait de couvrir davantage de motifs tactiques et stratégiques.

Voir le [nouveau contrat du coach](docs/llm_freedom/02_NOUVEAU_CONTRAT.md) et les [essais avant/après](docs/llm_freedom/04_COMPARAISON_AVANT_APRES.md).

## Coach hybride expérimental

Dans **Coaching**, choisir **Spécialisé (expérimental)**, puis un fournisseur Ollama, OpenRouter ou Gemini et le mode **Direct**. Fight et Defense partagent les preuves Stockfish et réutilisent les analyses lors des relances simples. Le coach classique reste le défaut et le repli ; les indices conservent le parcours existant. Voir [l’audit, les fichiers modifiés, les tests et les limites](docs/COACH_HYBRIDE.md).
