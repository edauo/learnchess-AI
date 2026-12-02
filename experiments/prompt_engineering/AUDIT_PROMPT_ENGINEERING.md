# Audit du laboratoire de prompting

Audit réalisé avant l’implémentation du laboratoire, le 19 novembre 2026.

Le code se trouve dans `test`. La route `POST /api/coach` de `backend/main.py` vérifie le FEN et les coups, transmet le contexte à `coach_orchestrator.coach` et prépare le résultat public avec `provider_status.public_answer`. Les échanges du navigateur sont associés au FEN. Le contexte transmis aux modèles est plafonné par `llm_service.conversation_context`.

`backend/llm_service.py` contient le prompt `COACH_SYSTEM`, les contraintes fonctionnelles `CONTEXT_SECURITY` et `GUIDED_SECURITY`, les constructeurs `discuss` et `explain`, puis le transport `complete`. Ollama utilise `/api/chat`. NVIDIA utilise OpenRouter Chat Completions. Le modèle, l’adresse Ollama et la clé OpenRouter sont lus dans l’environnement, chargé par `main.load_config`. Les générations finales sont libres. Les anciennes enveloppes JSON restent acceptées.

Les réglages actuels sont une température de 0,3 et 2 048 jetons de sortie par défaut, éventuellement remplacés par `COACH_TEMPERATURE` et `COACH_MAX_TOKENS`. Le contexte Ollama est de 8 192 jetons. `think: false` est transmis à Ollama. Le modèle NVIDIA précis configuré par défaut reçoit `reasoning.effort: none`. Le laboratoire doit conserver ces payloads pour toutes ses configurations.

`coach_agent.CoachAgent` gère les outils natifs ou les demandes JSON. `coach_tools.CoachTools` expose six opérations. `stockfish_service.Stockfish` effectue les recherches UCI, dont MultiPV à profondeur commune et avec cache. `position_evidence.PositionEvidence` vérifie les variantes avec python-chess et leur associe les scores côté blanc, la profondeur et les événements observés.

Le RAG documentaire est dans `rag/retriever.py`. `retrieve` recherche les fiches et exemples du corpus, avec des scores lexicaux et éventuellement des embeddings selon la configuration. `prompt_context` prépare les passages. Les fichiers de corpus et d’index restent en lecture seule pour le laboratoire.

`response_validator.validate_discussion`, `validate_opening_examples` et `validate_position_answer` effectuent les vérifications automatiques. Leurs règles reconnaissent une partie des affirmations. Une réponse qui passe ces contrôles nécessite encore une appréciation de son exactitude et de sa pédagogie.

## Intégration expérimentale retenue

Le laboratoire est créé dans `test/experiments/prompt_engineering/`. Il réutilise les constructeurs de messages et le transport de production dans un processus CLI distinct. La configuration A capture les messages exactement construits par `discuss` ou `explain`. L’interception temporaire du transport pendant cette capture reste dans le processus de laboratoire. Les autres configurations enrichissent une copie de ces messages.

Une préparation séparée fige les données Stockfish et les éventuels passages RAG. Toutes les configurations d’un même scénario reçoivent les mêmes données. Les générations de la campagne ne déclenchent aucune nouvelle recherche moteur ni décision d’agent. Cette expérience mesure l’effet du prompt sur la rédaction après fourniture des preuves. Elle ne mesure pas le changement de choix d’outils de l’agent complet.

Le laboratoire ajoute une bibliothèque d’exemples pédagogiques, un sélecteur déterministe, un exécuteur avec journal de résultats, une exportation HTML indépendante, une grille de notation humaine et une analyse des scores. Les traces d’erreur et les captures sont filtrées pour masquer les secrets. Une empreinte des fichiers existants permet de vérifier leur intégrité après les essais.

La campagne complète prévoit 20 scénarios, quatre configurations, deux fournisseurs et trois répétitions. Le lancement réel est explicite. Une campagne pouvant entraîner des frais nécessite une confirmation de coût. Les scores pédagogiques restent absents tant qu’aucune notation humaine n’a été importée.
