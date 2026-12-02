# Parcours direct Stockfish → Ollama — 22 novembre 2026

## Résultat et limite d'acceptation

Le délai de planification est supprimé pour une question explicite portant sur un seul coup légal et sur le classement Stockfish, dans la position connue. Le LLM rédige toujours la réponse, sans format de prose obligatoire. Le parcours dynamique reste utilisé pour les autres questions. Aucun fichier du projet principal n'a été modifié.

Le test réel confirme le fonctionnement et la réduction des délais. **La fiabilité pédagogique complète n'est pas acquise** : qwen2.5:3b produit encore des développements douteux que la validation partielle ne reconnaît pas toujours. Un statut `ok` signifie que les contrôles déterministes reconnus passent, pas que chaque interprétation stratégique est démontrée.

## Parcours

`/api/coach` → orchestrateur classique (ou entrée conversationnelle) → sélection conservatrice du coup → `CoachTools.analyze_candidate_move` → recherche Stockfish libre, puis recherche du candidat si nécessaire → preuves structurées → `llm_service.explain` → validation → au maximum une correction ciblée par le LLM.

Le parcours direct n'appelle ni `CoachAgent.run` ni une planification LLM. Les questions comparatives, hypothétiques, ambiguës, stratégiques ou guidées restent sur leur parcours existant. Les agents spécialisés et le mode hybride ne sont pas modifiés. La recherche documentaire n'est pas nécessaire pour cette demande déterministe : elle reste disponible sur les autres parcours. Des exemples RAG issus d'un autre FEN contaminaient les premières générations directes ; ils ne sont plus injectés ici.

Le contexte de génération contient le FEN courant, l'identité du coup, les cases contrôlées calculées avec python-chess, les preuves et scores Stockfish (point de vue Blancs), l'historique conversationnel et les préférences. Le prompt ne contient que le premier demi-coup de chaque preuve pour limiter les confusions ; les variantes légales complètes restent disponibles au validateur. La génération directe utilise une température de 0,1 et au maximum 512 tokens. Budget global : 35 secondes, incluant une correction éventuelle. Aucun texte échiquéen Python n'est substitué en cas d'échec.

Le cache Stockfish existant est conservé, avec ses clés strictes : FEN initial et historique rejoué, racines autorisées, nombre de variantes et limites de recherche. Il ne réutilise pas un résultat aux paramètres incompatibles.

## Fichiers modifiés pour ce travail

| Fichier sous test/ | Rôle |
|---|---|
| backend/direct_coach.py (nouveau) | Sélection directe, preuves, génération, correction et mesures |
| backend/coach_orchestrator.py | Branchement classique avant la planification |
| backend/conversational_coach.py | Même branchement pour le mode conversationnel |
| backend/coach_agent.py | `agent_deadline` renvoie un échec technique identifiable, sans leçon locale automatique |
| backend/llm_service.py | Consigne et budget de génération directe ; détails factuels transmis lors d'une correction |
| backend/factual_validation.py | Reconnaissance de « pion de e5 », cibles « les cases », contrôle explicite d'un roi/d'une dame de couleur connue lorsque son emplacement est invariant dans les preuves |
| backend/main.py | Transmission privée des preuves au dernier contrôle HTTP, puis retrait de ces preuves du JSON public |
| backend/provider_status.py | Diagnostic spécifique de délai de planification et conservation des mesures lors des erreurs |
| backend/stockfish_service.py | Journal de durée et succès du cache, sans changement des calculs ni des clés |
| tests/test_direct_coach.py (nouveau) | Sept tests de non-régression |
| docs/coach_direct_stockfish.md (nouveau) | Ce rapport |

Les fonctionnalités de jeu, sauvegarde et historique, le frontend, les contrats des spécialistes et la sélection des fournisseurs ne sont pas modifiés.

## Tests et mesures

Question exacte : « Pourquoi e5 est le meilleur coup d'après Stockfish ? »

Coups : `e2e4 c7c6 d2d4 d7d5`.

FEN : `rnbqkbnr/pp2pppp/2p5/3p4/3PP3/8/PPP2PPP/RNBQKBNR w KQkq - 0 3`.

Appels réels effectués via FastAPI TestClient, application fraîchement importée, vraies connexions HTTP Ollama et vrai Stockfish, bases SQLite temporaires. Fournisseur `ollama`, modèle déclaré et reçu `qwen2.5:3b`, endpoint local port 11434. Aucun adaptateur fournisseur simulé pour ces mesures.

| Cas | Durée totale côté client | Outils | Génération | Correction | Validation |
|---|---:|---:|---:|---:|---:|
| Avant, reproduction de référence | 32,03 s | — | planification expirée | — | repli Python `agent_deadline` |
| Avant, autre reproduction réussie du diagnostic | 20,8 s | — | parcours agentique | — | acceptée |
| Après, dernière version, moteur sans cache | 3,257 s | 614 ms | 2620 ms | aucune | 7 ms |
| Après, même application/position/paramètres, cache | 5,580 s | 2 ms | 2481 ms | 3082 ms | 9 ms cumulées |

Preuves logs du dernier couple d'appels :

```text
request_id=159dace9515a4d0bbd72edaaafcde8bf
coach.direct_route reason=explicit_stockfish_candidate move=e4e5
stockfish.search cache_hit=false depth_limit=17 time_limit=0.45 duration_ms=612
llm.call provider_called=ollama http_status=200 model_reported=qwen2.5:3b
coach.direct_validation accepted=true attempt=1 total_ms=3242

request_id=d26b10acba3b4a37aac55bb484fb75cf
stockfish.search cache_hit=true duration_ms=0
coach.direct_validation accepted=false rule=conversation_geometry_contradicted attempt=1
coach.direct_stage stage=correction duration_ms=3082
coach.direct_validation accepted=true attempt=2 total_ms=5574
```

Les deux réponses finales viennent d'Ollama, sans `agent_fallback`. Le premier texte explique correctement le déplacement du pion e4–e5, son contrôle de d6/f6 et le score +0,28 côté Blancs ; sa conclusion est peu pédagogique. Le deuxième texte corrigé conserve des justifications douteuses, notamment une promotion « rapide » du pion : ce défaut n'est pas reconnu par les contrôles actuels. Les mesures ne constituent donc pas une démonstration de qualité stable.

Des essais intermédiaires ont aussi produit des confusions roi/pion, captures fictives ou une variation de mat étrangère. Certains ont été rejetés, d'autres acceptés à tort. Le contexte a été réduit et certains motifs de validation renforcés ; les contrôles demeurent explicitement partiels. Un essai intermédiaire a échoué après deux générations et a renvoyé une erreur de validation distincte, sans leçon Python. Les mesures sont des observations locales, pas un benchmark statistique ni une garantie de délai.

Suite finale : **160 tests exécutés en 9,551 s ; 157 réussis, 3 ignorés, aucun échec.** Les sept nouveaux tests couvrent sélection conservatrice, absence de planification, rédaction par le LLM, correction ciblée, double rejet sans prose Python, absence de documents étrangers et contrôle géométrique du roi. Le septième scénario vérifie aussi qu'un délai agentique ne déclenche pas la leçon locale. Les tests existants couvrent notamment le cache/multi-PV, le RAG, les parcours guidés, les fournisseurs simulés et les fonctionnalités existantes. Les tests ignorés restent optionnels ; cette exécution ne valide pas NVIDIA réel.

## Exécution

Depuis le dossier `test/`, arrêter puis relancer le backend pour charger les nouveaux modules (le serveur précédemment actif n'a pas été redémarré par ce travail) :

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
```

Reproduction HTTP avec Ollama démarré et configuré :

```powershell
$payload = @{
    moves = @('e2e4','c7c6','d2d4','d7d5')
    question = "Pourquoi e5 est le meilleur coup d'après Stockfish ?"
    provider = 'ollama'
    mode = 'direct'
} | ConvertTo-Json
Invoke-RestMethod -Uri 'http://127.0.0.1:8765/api/coach' -Method Post -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($payload))
```

Vérifier `provider_used=ollama`, `direct_analysis`, les logs et lire la réponse : ne pas déduire sa qualité du seul statut HTTP. Répéter la requête dans le même processus pour observer `cache_hit=true`. En cas de double rejet, `error_category=validation` doit apparaître.

Tests :

```powershell
$env:GAMES_DB_PATH = Join-Path $env:TEMP 'coach-regression-games.db'
$env:PERFORMANCE_DB_PATH = Join-Path $env:TEMP 'coach-regression-performance.db'
$env:HYBRID_DB_PATH = Join-Path $env:TEMP 'coach-regression-hybrid.db'
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -q
```

Les événements `stockfish.search`, `coach.agent_tool`, `coach.direct_stage`, `coach.direct_validation`, `coach.direct_failure` et `llm.call` distinguent calcul, outils, génération, validation et correction. `direct_analysis.timings` conserve aussi les durées en cas de rejet. Une recherche compatible utilise le cache sans lancer le moteur à nouveau. Un dépassement du budget direct ou agentique est un échec technique identifiable, pas une réponse échiquéenne locale.
