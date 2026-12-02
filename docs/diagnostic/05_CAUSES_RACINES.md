# 05 — Causes racines

## Causes confirmées

| Gravité | Cause | Preuves | Pourquoi elle affecte la réponse |
|---|---|---|---|
| **Critique — empêche les tests live ici** | Le runtime Windows géré ne peut pas démarrer une boucle asyncio Python 3.14 : le self-pipe se bloque dans `socket.accept()`. | Dump de pile lors de `SimpleEngine.popen_uci()`; la fonction n’atteint pas le handshake UCI. `TestClient` complet est aussi resté bloqué. Le processus Stockfish direct UCI, lui, répond. | Les routes async, le transport LLM et l’adaptateur moteur de production ne peuvent pas être rejoués dans ce runtime; cela limite le diagnostic courant mais ne prouve pas que le poste utilisateur présente le même problème.
| **Élevée — route** | Le classifieur de règles ne reconnaît pas la formulation « Quel est le meilleur plan stratégique ? » comme une question sur le plan de la position. | `conversation.scope()` retourne `general`; `analysis_intent()` retourne `best`; les motifs `PLAN`/`PLAN_REQUEST` exigent d’autres formulations. La logique de `coach()` fait donc passer ce texte par `general_answer()`. | Stockfish et les preuves positionnelles peuvent ne pas être appelés; le modèle/RAG doit inférer la pertinence du FEN sans contexte moteur.
| **Élevée — génération** | Le petit modèle historique produit des erreurs factuelles et des justifications fabriquées même avec une preuve moteur fournie. | Campagne de 72 générations, même empreinte de code; exemple e5 → fausse pièce/case contrôlée, rejetée; plusieurs sorties incorrectes supplémentaires dans `revue.md`. | Le texte peut déformer les faits avant validation; les rejets conduisent au fallback plutôt qu’à une explication pédagogique rédigée.
| **Élevée — validation** | Les contrôles déterministes ne couvrent qu’un sous-ensemble de la sémantique. | Revue humaine des mêmes résultats : réponses acceptées avec fausse illégalité de g4, fausse explication d’illégalité de Qh5, meilleur coup d4 contredit par les preuves et erreur sur Kf6. Le code annonce une validation partielle (`recognized_deterministic_claims`, `complete: false`). | Une réponse fluide et acceptée peut encore induire le joueur en erreur; le statut « accepted » ne garantit ni correction exhaustive ni qualité pédagogique.
| **Moyenne à élevée — repli** | Le fallback local assemble des formulations déterministes et des observations, sans rédacteur libre. | `position_response()` produit `required` + faits; la revue historique montre des réponses locales factuelles mais génériques/incomplètes, et des fiches qui ne couvrent pas toutes les questions. | Quand un modèle est rejeté ou indisponible, l’utilisateur reçoit un texte sûr sur les faits reconnus, mais souvent sans raisonnement pédagogique adapté à sa question.
| **Moyenne — RAG** | La recherche lexicale peut privilégier un passage thématiquement éloigné ou retourner aucun passage utile. | S02 renvoie `time_postgame` pour une question sur mat tactique; S03/S10 n’ont aucun document; S09 renvoie correctement `sicilian_defense`. | Une fiche hors sujet peut diluer le prompt si elle est effectivement incluse. Pour S02/S03, son injection dans une génération actuelle n’est pas démontrée.

## Causes non déterminées

- Aucune cause de dérive actuelle n’est démontrée dans le prompt OpenRouter/NVIDIA, car aucune requête n’a pu joindre le fournisseur.
- Aucun défaut de score, perspective blanche/noire, profondeur ou légalité PV n’a été trouvé dans les dix UCI directs. L’adaptateur Python de production n’a toutefois pas été exécuté dans ce runtime.
- Les scénarios S07 et S10 n’ont pas de réponse intégrée enregistrée; la logique de contexte est vérifiée statiquement et par tests unitaires ciblés, pas par génération live.
- Le RAG incorrect S02 est mesuré au retriever autonome; l’effet causal sur la réponse du coach reste non déterminé.

## Hypothèses à tester plus tard

1. Les formulations françaises non couvertes par les motifs (ex. « meilleur plan stratégique », « pourquoi ce coup » sans notation) font basculer des questions positionnelles vers « general ».
2. Un deuxième appel de réparation peut répéter le même biais de rôle/pièce, car le rejet donne des faits correctifs, mais ne change ni le modèle ni le mode de génération.
3. Les exemples documentaires et les passages de théorie peuvent être pris pour des preuves d’une position courante si leur portée FEN n’est pas claire. Les validateurs tentent de l’empêcher; mesurer le taux réel exige des traces de prompt.

## Synthèse de certitude

Confirmé : défaut lexical de routage S05; récupération RAG hors sujet S02; erreurs LLM et faux positifs de validation dans la campagne historique réelle; limitation de runtime asyncio; conversions UCI/Python cohérentes sur les dix cas testés. Non déterminé : réponse réelle du coach pour ces dix formulations dans le runtime actuel.
