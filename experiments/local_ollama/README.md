# Banc d'essai privé A/B/C : analyse locale et Ollama

Tout le code et les résultats de cette expérience restent dans ce dossier. Aucune route API, aucun service, validateur, prompt existant ni fichier `.env` n'est modifié. C n'est pas intégré à l'application. Le serveur web peut rester arrêté : le script appelle les services Python existants dans un processus indépendant, avec de vrais appels HTTP à Ollama et le vrai moteur Stockfish.

## Lancement

Depuis `C:\Users\mouad\Documents\ChatGPT\Chess pfa\test`, avec l'environnement existant et Ollama démarré :

```powershell
.\.venv\Scripts\python.exe -B experiments/local_ollama/run.py --repetitions 3 --depth 17 --seconds 0.45 --output experiments/local_ollama/results/nouvelle_campagne
```

Le dossier de sortie doit se trouver sous `experiments/local_ollama/`. Choisir un nouveau nom à chaque lancement : les résultats existants ne sont pas écrasés. Sans `--output`, un sous-dossier horodaté est créé. Les paramètres de recherche sont communs aux trois méthodes ; aucun paramètre de production n'est changé.

Le chargement de `test/.env` réutilise `backend.main.load_config` : les variables déjà définies dans le processus sont prioritaires. `OLLAMA_MODEL` doit valoir `qwen2.5:3b` ; le script lève une erreur si un autre modèle est sélectionné. Il utilise `OLLAMA_URL`, `OLLAMA_TIMEOUT_SECONDS` et `STOCKFISH_PATH` habituels, sans enregistrer de clé ni de configuration secrète. Le moteur est trouvé par le service existant. La configuration Ollama de production n'est pas modifiée.

Cas principal seulement, trois répétitions :

```powershell
.\.venv\Scripts\python.exe -B experiments/local_ollama/run.py --case caro_1 --repetitions 3 --output experiments/local_ollama/results/nouvel_e5
```

Six questions initiales et deux positions supplémentaires : **12 cas × 3 répétitions × 3 méthodes = 108 enregistrements**. B ne génère une réponse que pour les trois questions explicitement éligibles au parcours direct : au maximum 9 réponses finales B, avec éventuellement une correction par réponse. C peut produire 36 réponses finales, avec éventuellement une correction. Les limites par tentative HTTP restent celles du service existant ; le banc fixe une échéance globale de 45 s par méthode. Les résultats et le rapport sont sauvegardés après chaque groupe A/B/C.

Commande utilisée pour la campagne livrée :

```powershell
.\.venv\Scripts\python.exe -B experiments/local_ollama/run.py --repetitions 3 --depth 17 --seconds 0.45 --output experiments/local_ollama/results/campaign_20261122
```

## Méthodes

- **A — Local** : `coach_orchestrator.coach(..., provider='local')`. Le texte exact retourné est conservé, sans réécriture. L'instrumentation observe les preuves au passage dans `position_response`, sans changer son résultat. Un audit a posteriori utilise les validateurs existants mais ne remplace pas la réponse de A.
- **B — Direct actuel** : test d'éligibilité par `direct_coach.explicit_move`, puis appel de `direct_coach.answer` avec ses prompts, sa génération, ses contrôles et sa correction existants. Les autres questions ont le statut `unsupported` ; elles ne sont remplacées ni par le parcours dynamique ni par une réponse inventée. Les contrôles finaux de faits/géométrie de la frontière HTTP sont aussi exécutés en appelant les fonctions existantes.
- **C — Local puis Ollama** : réutilisation du texte et des preuves exacts de A pour cette répétition. Pas de deuxième recherche susceptible de changer les faits. Envoi de la question originale, du FEN, du texte local, des preuves structurées et du diagnostic de légalité au service Ollama existant. Seul le prompt C, dans `run.py`, est expérimental. Contrôles `Conversation.validate`, puis contrôles finaux existants. Une correction ciblée au maximum ; un second rejet ne devient pas une leçon Python.

Les appels LLM B/C utilisent le réglage existant `task='direct_candidate'` : température 0,1 et au maximum 512 tokens, sans imposer de format à la réponse. Cela réutilise la configuration de la fonction existante, sans modifier ses paramètres globaux. Le prompt C reste identique pendant toute une campagne.

A et B appellent les méthodes existantes `analyse` et `analyse_multi` respectivement. Les limites configurées sont les mêmes, mais ces deux algorithmes de service peuvent atteindre des profondeurs et scores différents : ce n'est pas une comparaison à preuve strictement identique entre A et B. `engine_calls` enregistre les FEN, racines, limites, profondeurs, scores et variantes réellement reçus. La comparaison A/C utilise strictement les mêmes preuves. Le moteur, son hash UCI et le cache B restent chauds ; l'ordre B/C alterne entre les répétitions. Aucun historique conversationnel n'est ajouté entre les questions, même lorsqu'une formulation ressemble à une relance.

## Résultats

La campagne livrée se trouve dans `results/campaign_20261122/` :

- `results.jsonl` : un objet par méthode/cas/répétition, réponses finales, générations brutes accessibles, contrôles et motifs précis, légalité, routage, preuves, appels moteur et durées.
- `report.md` : synthèse automatique et réponses intégrales A/B/C, y compris les tentatives rejetées.
- `metadata.json` : protocole et empreintes des fichiers backend/frontend et de `.env` avant la campagne ; `production_unchanged` vérifie qu'ils n'ont pas changé pendant celle-ci.
- `summary.json` : statistiques de statut, durée, appels et rejets de cette campagne.
- `revue.md` : lecture critique des résultats observés, distincte des verdicts du validateur.

Un essai préalable de deux cas, distinct de la campagne, est conservé dans `results/smoke_20261122/`.

`results.jsonl`, `report.md` et `metadata.json` sont produits par le script pour chaque nouvelle campagne. `revue.md` et `summary.json` ont été ajoutés après inspection de la campagne livrée ; une nouvelle campagne demande une nouvelle lecture critique. Aucun statut automatique ne remplace cette lecture.

### Lecture des champs

`status` distingue `local_completed`, `accepted`, `rejected`, `unsupported` et `technical_error`. `accepted` signifie seulement que les contrôles déterministes partiels passent. **Ce n'est pas une note de correction échiquéenne.** `human_review` est laissé non renseigné dans les résultats bruts ; les observations éditoriales sont séparées dans `revue.md`.

`duration_ms` mesure le travail de la méthode. Pour C, il s'agit du supplément génération/validation ; `total_including_local_ms` y ajoute le coût de A, et `local_base_record` identifie exactement sa source. Les durées des tentatives et des validations sont enregistrées séparément. Les événements incluent aussi les mesures du moteur et du cache.

`provider_requested`, `provider_called`, `provider_used` et `model_reported` distinguent la demande, un appel réel et l'utilisation d'une réponse validée. Un rejet peut donc avoir `provider_called=ollama` et `provider_used=null`. B non pris en charge n'appelle aucun fournisseur.

`attempts` conserve le résultat brut retourné par `llm_service.complete` avant validation, y compris les réponses ensuite rejetées. Ce n'est pas le corps HTTP brut : une réponse rejetée à l'intérieur du décodeur de transport peut ne pas être accessible. Dans ce cas, le motif technique est conservé sans inventer de texte. `validation_checks` conserve les fragments rejetés et les détails correctifs disponibles. Ces fichiers sont privés au banc, pas destinés au frontend.

Le diagnostic de légalité distingue aussi la notation d'une capture : `Qxg4` sur la position initiale est accepté par `python-chess.parse_san` comme le déplacement légal `Qg4`, alors que g4 est vide. Le banc note `capture_marker_without_capture` et conserve la notation canonique. Il ne modifie pas le parseur ou le validateur de l'application. Un validateur peut donc rejeter une phrase « Qxg4 est illégal » à cause de cette tolérance : le rapport doit exposer ce désaccord plutôt que le compter comme un succès pédagogique.

## Tests du banc

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s experiments/local_ollama -p test_harness.py -v
```

Ces six tests utilisent des doubles de fournisseur pour contrôler la conservation exacte de A, l'éligibilité de B, les trois positions, la légalité, les générations rejetées, les corrections, les interruptions et la question originale de C. Ils ne constituent pas une validation d'Ollama réel. La campagne JSONL constitue la preuve des appels réels.

Régression existante, avec bases de test isolées sous ce dossier :

```powershell
$env:GAMES_DB_PATH = Join-Path $PWD 'experiments/local_ollama/.tmp/games.db'
$env:PERFORMANCE_DB_PATH = Join-Path $PWD 'experiments/local_ollama/.tmp/performance.db'
$env:HYBRID_DB_PATH = Join-Path $PWD 'experiments/local_ollama/.tmp/hybrid.db'
New-Item -ItemType Directory -Force experiments/local_ollama/.tmp | Out-Null
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -q
```

## Limites

Échantillon réduit, un modèle, une machine, ordre partiellement fixe et moteur chaud. Les taux d'acceptation B/C portent sur des couvertures différentes. Pas de notation aveugle par des joueurs, pas de mesure statistique de compréhension ou de progression. La base locale peut manquer de contexte, reformuler une notation tolérée ou répondre à une autre intention. C peut amplifier ces défauts. Les validateurs restent incomplets : l'évaluation exige la lecture des réponses et des preuves, pas seulement un statut `accepted`.
