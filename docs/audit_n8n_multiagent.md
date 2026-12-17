# Audit et intégration n8n — 7 décembre 2026

## État de départ

- Le dépôt `test` avait un arbre de travail propre sur `master`; `origin` est `https://github.com/edauo/learnchess-AI.git`. La branche locale `feature/n8n-multiagent` a été créée sans checkout distant ni clone.
- Le frontend FastAPI possède déjà une analyse différée de 110 ms après changement de position. `/api/analysis` appelle Stockfish, et l’interface écarte les réponses quand la révision ou le FEN ne correspondent plus. Les recherches coach ont un cache borné dans `Stockfish.analyse_multi`; les recherches sont sérialisées par verrou.
- FastAPI rejoue et valide l’historique à l’entrée. Le coach existant apporte déjà analyse Python, validation factuelle, fournisseurs Ollama/OpenRouter et RAG local. Le fournisseur Gemini est actuellement utilisé par les scripts de benchmark, pas par l’adaptateur de production.
- `knowledge/` et `rag/vector_store/` forment le corpus pédagogique. Les datasets de génération et benchmarks sont dans des répertoires distincts. `benchmark_engines/positions.json` a dix positions, mais le rapport disponible pour le run pilote du 28 novembre ne couvre que 3 positions. Le stockage `benchmark_engines/outputs/engine_raw.jsonl` comprend des analyses précédentes des dix positions; elles sont réutilisables sous contrôle de correspondance positionnelle.
- Présence de Docker, Ollama et nvidia-smi. Le GPU détecté est une NVIDIA RTX 3050 avec 4096 MiB VRAM et aucun processus GPU observé. Les appels CIM de mémoire système sont refusés dans cette session; RAM totale non constatée. Le binaire Stockfish est dans le projet voisin `LearnChessAI`, absent du PATH mais résolu par l’application. Les services Docker/Ollama n’ont pas été sollicités pendant cet audit.

## Décisions d’intégration

1. FastAPI demeure la frontière de validation et la source d’identité de partie/position.
2. L’analyse frontale existante reste asynchrone et ne lance jamais de LLM/RAG. Un ping de faits vers n8n n’est tenté qu’avec `N8N_BASE_URL` configurée; il est dédupliqué par partie/FEN.
3. Une question peut interroger le cache Stockfish existant puis produit des faits python-chess. Un appel n8n A, puis B, est possible uniquement dans le parcours de question. Tout timeout, réponse obsolète ou panne revient au coach natif.
4. Les JSON exportés sont inactifs et sans secrets. Le workflow B est un point de départ asynchrone (202 queued); la livraison différée et l’UI de streaming restent à réaliser.
5. Les datasets et résultats existants n’ont pas été réécrits. Aucun calcul de benchmark manquant n’est fabriqué.

## Capacités actuelles et travaux restants

- Intégré ici: adaptateur n8n configurable, exports A/B, génération de facts déterministes, garde d’identité FEN/request, timeout/fallback, frontière de déclenchement question seule. Les exports sont des scaffolds: A valide et retourne les facts fournis; B classe puis met en file. Il n’y a pas encore de nœuds RAG/LLM/validation reliés.
- À valider dans l’environnement utilisateur: import/activation n8n, auth webhook, Ollama, RAM/VRAM sous charge, Gemini de production, mesures de latence et fluidité.
- À réaliser: nœuds d’analyse Python/Stockfish et routeur fournisseur production avec Gemini, FINETUNED; vrai RAG conditionnel dans n8n ou délégation au retriever Python; endpoint de résultat différé/polling; validation d’affirmations à partir des preuves n8n avant publication (actuellement une réponse externe qui ne satisfait pas le validateur serveur tombera en fallback local); instrumentation de bout en bout.
- Objectifs <2 s et <10 s non validés. Les sorties moteur préexistantes déclarent environ 0,5 s pour une recherche de profondeur 14 dans une expérience historique, mais ceci n’est pas une nouvelle mesure sur l’intégration.

## Test local n8n observé

- Les workflows A et B apparaissent séparément dans n8n et restent non publiés.
- A: avant configuration d’authentification, écoute temporaire `/webhook-test/learnchess/facts`, POST d’un payload synthétique; réponse `facts_only`, exécution réussie. Après ajout de Header Auth partagé, le trigger reçoit le payload avec le bon en-tête, mais les nœuds aval n’ont pas exécuté et la réponse HTTP était vide.
- B: les premiers POST de test ont renvoyé HTTP 200 sans corps. Le nœud Code n’accédait pas correctement à l’entrée (`$json` et `$env` dans le Code node). Le code local de l’export et le brouillon n8n sont corrigés pour utiliser `$input.first().json` et le champ provider fourni. L’exécution manuelle du nœud corrigé a produit un item avec `classification.needs_rag=true`, `provider=LOCAL`, `status=ready_for_model`; toutefois l’appel webhook temporaire a encore renvoyé 200 vide. B n’est donc pas validé de bout en bout.
- Un credential Header Auth partagé est créé dans l’espace personnel n8n et sélectionné sur les Webhook nodes A et B. Le `.env` privé contient `N8N_BASE_URL`, les chemins de webhooks et `N8N_WEBHOOK_TOKEN`; la valeur du secret n’est pas consignée dans ce rapport. Le backend n’a pas encore été redémarré avec cette configuration.
- Le terminal ne peut pas accéder à l’API Docker (`permission denied` sur le pipe Docker Desktop). Aucun workflow n’a été publié/activé. La publication est requise pour les URLs de production et demande une confirmation explicite juste avant activation.
