# 02 — Traces du pipeline

## Fichiers produits

- [`sync_traces.jsonl`](sync_traces.jsonl) — dix FEN/questions, classification synchrone, recherche RAG, lignes UCI brutes Stockfish profondeur 8, conversion de la PV et du score, validation de légalité et coups de référence.
- [`sync_summary.json`](sync_summary.json) — synthèse des tests exécutés et des limites d’intégration.
- [`run_sync_diagnostic.py`](run_sync_diagnostic.py) — harnais isolé qui reconstruit les scénarios et écrit les deux fichiers ci-dessus.
- [`run_diagnostic.py`](run_diagnostic.py) — harnais d’intégration supplémentaire pour capturer prompts et corps HTTP, non arrivé à la première requête dans ce runtime.

Les JSONL séparent les observations brutes UCI (`stockfish.raw_uci`) des objets convertis par le harnais (`stockfish.python_converted`). Ils consignent aussi FEN, trait, intention/scope classifiés, passages RAG, référence attendue et résultat de relecture légale.

## Ce qui a été exécuté

- Dix positions FEN légales documentées dans le harnais. Chaque coup de référence fourni dans les questions de coup a été parsé et confirmé légal par `python-chess`.
- Stockfish 19 lancé directement en UCI à profondeur fixe 8, un thread et 32 Mo hash pour chaque position. La sortie `info` et `bestmove` est conservée. Toutes les PV retournées ont été rejouées légalement.
- Les conversions observées de PV et de scores ont été comparées aux fonctions de production `chess_analysis.move_line()` et `stockfish_service.score_data()` : correspondance sur les dix positions, y compris le mat en un de S02.
- Recherche lexicale RAG avec scores et identifiants des documents; aucun embedding dense n’a été sollicité.
- 20 tests Python synchrones ciblés passés (faits/validateurs et contexte conversationnel) et 13 tests frontend Node passés.
- Une campagne réelle antérieure du 22 novembre, conservée dans `experiments/local_ollama/results/campaign_20261122/`, contient 108 lignes et 72 générations Ollama. Les 37 empreintes backend/frontend de son manifeste ont été comparées au code présent : 37/37 identiques. Cette campagne portait sur 12 cas Caro-Kann, Italienne et finales, et non sur les dix scénarios exacts ici.

## Ce qui n’a pas pu être capturé dans cette exécution

- **Aucun prompt ou texte de réponse LLM pour les dix scénarios actuels.** `asyncio.run()` ne démarre pas dans le runtime Windows géré : le dump Python 3.14 se bloque pendant l’initialisation du self-pipe asyncio dans `socket.accept()`. `python-chess.SimpleEngine.popen_uci()` est bloqué au même stade avant le handshake. Pour éviter cette dépendance, les recherches du jeu de dix positions ont été faites en UCI direct; elles testent Stockfish et les conversions, pas le transport/API de production.
- **Ollama** : endpoint local non joignable / aucun port en écoute.
- **OpenRouter** : la vérification non authentifiée de l’endpoint `/api/v1/models` échoue depuis le runtime par `HttpRequestException`. La clé configurée n’est ni imprimée ni envoyée par cette vérification. Aucun essai de génération NVIDIA n’a été compté comme test.
- La découverte Python complète n’a pas fini : le premier test HTTP `TestClient` est resté bloqué et a dû être interrompu. Les tests synchrones ciblés ont été lancés séparément.

## Enregistrement historique réel, même source de production

La campagne locale/Ollama du 22 novembre est pertinente car ses empreintes de code de production sont identiques à celles auditées. Elle rapporte : A = 36 réponses locales; B = 4 acceptées, 5 rejetées, 27 non prises en charge; C = 17 acceptées, 19 rejetées. B a eu 11 rejets sur 15 générations; C 40 sur 57. Le fournisseur/modèle déclaré est Ollama `qwen2.5:3b`. Les fichiers `results.jsonl`, `report.md`, `revue.md` et `metadata.json` contiennent prompts de campagne, preuves, tentatives et motifs. Ces chiffres ne sont pas les résultats des dix scénarios présents et ne mesurent pas directement la qualité humaine.

## Secrets

Les traces courantes n’incluent aucun contenu `.env` sensible. Le harnais réseau retire les en-têtes de requête et masque les motifs de jetons connus avant l’écriture. Les paramètres enregistrés indiquent seulement présence booléenne d’une clé, nom du modèle et budgets utiles.
