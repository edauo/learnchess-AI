# 01 — Architecture réelle du coach

## Périmètre observé

Audit du dossier `test/` uniquement. L’application expose un backend FastAPI, une interface web, un moteur UCI Stockfish et une recherche documentaire locale. Aucun service d’agent externe au backend n’est nécessaire.

## Parcours d’une requête

1. **Interface.** `frontend/app.js` assemble la question, le fournisseur, le mode, la position visible, l’historique de dialogue, le niveau d’indice et les métadonnées de partie. `sendCoach()` envoie le tout à `POST /api/coach`. Les réponses qui ne correspondent plus au FEN/révision affichés sont ignorées; le texte de `data.text` est rendu avec l’étiquette de fournisseur.
2. **Réception et validation du contexte.** `backend/main.py:create_app()` déclare `/api/coach`. `CoachRequest` borne les champs et types. `checked_position()` reconstruit l’échiquier depuis le FEN initial et les coups UCI, en vérifiant la légalité. Le FEN courant est recalculé côté serveur; les données du navigateur ne font pas autorité.
3. **Historique.** `DialogueTurn` reçoit question, réponse et métadonnées facultatives de FEN/partie/demi-coup. Le parcours classique ne garde que les tours sans FEN ou du FEN courant. `conversational_coach.py:scoped_history()` accepte aussi un ancien FEN uniquement dans la même partie identifiée. `llm_service.py:conversation_context()` conserve les échanges récents qui tiennent dans le budget de contexte.
4. **Sélection du parcours.** `main.py` utilise le coach conversationnel seulement si l’application a été créée avec cette capacité, si `COACH_CONVERSATIONAL=1` et si le fournisseur n’est pas `local`. Sinon, `coach_orchestrator.py:coach()` choisit l’analyse classique. Le parcours hybride est distinct et opt-in (`coach_mode=hybrid` avec un identifiant de conversation); il appelle `hybrid_coach.py` puis peut revenir au parcours de base.
5. **Intention et portée.** `coach_orchestrator.py` combine `conversation.scope()`, les expressions régulières locales (`OVERVIEW`, `PLAN_REQUEST`, continuation, menace), `intent()` et `coach_intent.py:analysis_intent()`. Il choisit notamment théorie générale, question de règles, menace, plan, coup, comparaison, variante ou indice. Ce n’est pas un classifieur appris.
6. **Analyse d’échecs.** `coach_tools.py` expose au planificateur des outils bornés. `stockfish_service.py:Stockfish` lance le moteur via `python-chess`, configure un thread et 32 Mo de hash, et exécute une recherche sous limite profondeur/temps. `Stockfish._result()` convertit la PV UCI en SAN via `chess_analysis.move_line()` et met le score au point de vue des Blancs via `score_data()`.
7. **Interprétation Python.** `chess_analysis.py`, `targeted_analysis.py`, `piece_analysis.py` et `position_evidence.py` rejouent les variantes et produisent faits géométriques, comparaisons, plans/menaces déterministes et preuves avec FEN/source. Une PV est une continuation calculée, pas une preuve qu’elle est forcée.
8. **RAG.** `rag/retriever.py:retrieve()` utilise l’index lexical persisté (`rag/vector_store/index.json`); l’index dense est facultatif et peut s’appuyer sur Ollama pour les embeddings. Selon le parcours, `references()` fournit des passages à `llm_service.explain/discuss()` ou l’agent peut appeler un outil de recherche. Les fiches théoriques et les exemples de positions sont distingués.
9. **Construction du prompt et modèle.** `llm_service.py` définit `COACH_SYSTEM`, les contraintes fonctionnelles, le contexte de position/historique/preuves et appelle Ollama (`/api/chat`) ou OpenRouter (`/api/v1/chat/completions`, modèle NVIDIA configuré). `coach_agent.py:CoachAgent.run()` peut faire une boucle de décisions/outils puis une réponse finale libre; protocole d’outils natif si le fournisseur le déclare, sinon JSON.
10. **Validation et réparation.** Selon le parcours : `response_validator.py`, `fact_guard.py`, `factual_validation.py` et/ou les validateurs hybrides contrôlent forme, mouvements, scores, citations, géométrie, mode guidé et faits reconnus. Le parcours d’explication classique peut retenter une fois avec le motif du rejet; l’agent peut faire une réparation puis repli local. `main.py:checked_public()` applique une dernière validation factuelle/géométrique.
11. **Erreurs et repli.** `LLMUnavailable` garde une catégorie et un motif (configuration, réseau, HTTP, réponse, délai, validation). Le fournisseur demandé n’est pas remplacé silencieusement : le backend présente un statut d’erreur et une action explicite « Utiliser l’analyse locale ». Certaines validations de règles peuvent, elles, être calculées localement sans appel de modèle.
12. **Réponse affichée.** `provider_status.py:public_answer()` normalise fournisseur demandé/appelé/utilisé, modèle, erreur et texte public. `main.py` renvoie réponse, FEN, révision et drapeau solution cachée; `frontend/app.js` n’affiche que le résultat correspondant au contexte courant.

## Configuration constatée

- Le fichier `.env` contient les noms de configuration Ollama et OpenRouter. Aucune valeur secrète n’est recopiée dans ce rapport ni dans les traces.
- L’URL Ollama configurée est locale; aucun serveur n’écoutait sur `127.0.0.1:11434` pendant l’audit.
- La variable `COACH_CONVERSATIONAL` n’est pas définie dans `.env`. Le défaut `0` désactive donc le parcours conversationnel à moins que l’environnement du processus le définisse autrement.
- Le modèle OpenRouter effectif par défaut est `nvidia/nemotron-3.5-lightning:free`. Le point d’accès OpenRouter était inaccessible depuis ce runtime; aucune génération NVIDIA n’a été lancée.
- Stockfish 19 est présent. L’UCI direct fonctionne. L’adaptateur Python `SimpleEngine` ne passe pas son démarrage dans ce runtime (voir les rapports 02/05).

## Instrumentation existante et lacunes

`coach_diagnostics.py:event()` journalise identifiant de requête, codes, compteurs et booléens, mais interdit les prompts, textes de réponse, URLs, exceptions détaillées et secrets. `llm_service.py` peut journaliser un texte Ollama local si `COACH_TRACE_MODEL_TEXT=1`, mais ne constitue pas une trace complète multi-fournisseur. Il n’existe pas de capture persistée intégrale UCI → prompt → réponse → validateur dans le parcours normal. Le harnais ajouté dans ce dossier est isolé du code de production.
