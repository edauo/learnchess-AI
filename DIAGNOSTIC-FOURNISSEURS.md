# Diagnostic des replis du coach

## Résultats

Essais effectués le 13 novembre 2026, en mode **Direct**, depuis la position initiale `rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1`. Les deux questions ont été envoyées à chaque fournisseur.

- **A** — « Quelle est la meilleure séquence ? »
- **B** — « Pourquoi h3 ? »

Sur l’application déjà ouverte (port 8765), les six appels à `POST /api/coach` ont abouti. A et B ont affiché `repli local` pour NVIDIA et Ollama, et `local` pour Analyse locale. Cette instance tournait sans la nouvelle instrumentation. Les causes ci-dessous sont celles observées sur une instance instrumentée séparée, avec les réglages trouvés dans l’environnement de test. L’environnement interne du processus déjà ouvert n’a pas été inspecté.

| Fournisseur et configuration de l’essai | Question | Résultat | Cause ou preuve |
| --- | --- | --- | --- |
| NVIDIA via OpenRouter, configuration disponible | A | `repli local` | `openrouter_key_missing`. Aucun appel HTTP ni contenu à valider. Trace `ec9bf306…`. |
| NVIDIA via OpenRouter, configuration disponible | B | `repli local` | Même cause. Trace `715f3cb4…`. |
| Ollama, adresse par défaut `127.0.0.1:11434` | A | `repli local` | `ConnectError` en 2 129 ms. Aucune réponse HTTP. Trace `a65865cf…`. |
| Ollama, adresse par défaut `127.0.0.1:11434` | B | `repli local` | `ConnectError` en 2 051 ms. Aucune réponse HTTP. Trace `3b61736e…`. |
| Analyse locale | A | `local` | `local_requested`. Trace `f0976138…`. |
| Analyse locale | B | `local` | `local_requested`. Trace `651baca8…`. |
| Ollama isolé, modèle demandé `qwen2.5:3b` | A | `repli local` | HTTP 404 en 37 ms. Le corps d’erreur signale un modèle introuvable et `/api/tags` ne liste que `qwen3:0.6b`. Trace `85fdc7d2…`. |
| Même serveur isolé, modèle installé `qwen3:0.6b` | A | `ollama` | HTTP 200 en 2 390 ms, dont 247 ms de génération rapportés par Ollama. Validation acceptée. Trace `f1ff73d1…`. |
| Même serveur isolé, modèle installé `qwen3:0.6b` | B | `ollama` | HTTP 200 en 812 ms, dont 488 ms de génération rapportés par Ollama. Validation acceptée. Trace `83c0814a…`. |

`test/.env` était absent. Aucune des quatre variables `OLLAMA_URL`, `OLLAMA_MODEL`, `OPENROUTER_API_KEY` et `OPENROUTER_MODEL` n’était définie dans les environnements de processus, utilisateur ou machine inspectés. Aucun serveur Ollama n’écoutait sur le port par défaut lors de la vérification. Le test isolé a utilisé une copie temporaire du modèle existant et des réglages limités au processus de test. Le nom NVIDIA configuré par défaut, `nvidia/nemotron-3.5-lightning:free`, figure au catalogue public. L’authentification, le routage du modèle et sa réponse au prompt restent à vérifier avec une clé. [Fiche du modèle OpenRouter](https://openrouter.ai/nvidia/nemotron-3.5-lightning:free)

## Pipeline, prompt et validation

1. `backend/main.py` · `ask` valide le FEN et rejoue les coups avant d’appeler le coach. `load_config` lit uniquement le `.env` de `test`. Les variables déjà présentes dans le processus priment, même lorsqu’elles sont vides.
2. `backend/coach_orchestrator.py` · `coach` détecte l’intention, consulte Stockfish et construit des faits. Il appelle `choose` pour un fournisseur distant ou Ollama seulement s’il reste des faits sélectionnables. Le mode guidé, certaines réponses immédiates et l’absence de faits peuvent donner `local` avec un fournisseur sélectionné. Une erreur d’analyse affiche `moteur indisponible`.
3. `backend/llm_service.py` · `choose` envoie deux messages. Le message système demande de choisir et classer jusqu’à quatre identifiants et de choisir le style `0` ou `1`. Le message utilisateur contient la question, le mode et les faits numérotés. Le FEN et la variante complète ne sont pas transmis comme champs indépendants. L’appel Ollama utilise `/api/chat`, le schéma JSON, `think: false`, 160 jetons et un contexte de 4 096. OpenRouter utilise `/api/v1/chat/completions`, `json_object` et un maximum de 512 jetons. Les deux réglages HTTPX sont à 25 s par opération. Les deux erreurs Ollama mesurées sont des échecs de connexion, avant ce délai.
4. `backend/llm_service.py` · `choose` vérifie le statut HTTP, lit l’enveloppe puis décode le texte du modèle. Les erreurs réseau, HTTP et de décodage traitées sont remontées sous forme de `LLMUnavailable`. Le journal indique à quelle étape elles se sont produites.
5. `backend/response_validator.py` · `validate_selection` exige un objet avec exactement `facts` et `style`. Le style est un entier 0 ou 1. La liste doit contenir un à quatre identifiants entiers, distincts et dans la plage disponible. Les booléens sont rejetés. L’orchestrateur affichait déjà `repli local` aussi bien pour `LLMUnavailable` que pour une sélection invalide, ce qui masquait la différence à l’écran.

Les deux contenus bruts Ollama ont été inspectés pendant les essais contrôlés. Voici les valeurs exactes du champ texte, présentées sur une ligne pour B.

| Question | Nombre de faits transmis | Contenu du modèle | Validation |
| --- | --- | --- | --- |
| A | 7 | `{"facts":[0,1,2,4],"style":1}` | Acceptée |
| B | 4 | `{"facts":[0,1,2,3],"style":1}` | Acceptée |

Les cas simulés côté OpenRouter distinguent HTTP 429, contenu vide avec arrêt `length`, contenu non JSON et JSON décodable rejeté. Les deux derniers rejets simulés sont un tableau à la racine (`object_required`) et des identifiants dupliqués (`duplicate_fact_ids`). Ils démontrent la distinction entre étapes. Aucun rejet de validation n’a été observé sur une génération réelle pendant ce diagnostic.

## Preuves dans les journaux

Extraits des essais réels, avec les champs utiles à la lecture. Un même `request_id` relie la réception de la question, le routage, l’appel, la validation et le résultat.

```jsonl
{"event":"llm.call","request_id":"ec9bf30612584e769c90fd4f36679d17","provider_called":null,"outcome":"skipped","reason":"openrouter_key_missing","response_received":false}
{"event":"coach.selection","request_id":"ec9bf30612584e769c90fd4f36679d17","validation":"not_run","fallback_reason":"openrouter_key_missing"}
{"event":"llm.call","request_id":"a65865cfd63b4ca0bcd5c6d906d3dfae","provider_called":"ollama","outcome":"failed","reason":"ConnectError","http_status":null,"response_received":false,"duration_ms":2129}
{"event":"coach.selection","request_id":"a65865cfd63b4ca0bcd5c6d906d3dfae","validation":"not_run","fallback_reason":"ConnectError"}
{"event":"llm.call","request_id":"85fdc7d2eaeb44938f99298c80375720","provider_called":"ollama","outcome":"failed","reason":"http_404","http_status":404,"response_received":true,"model_content_received":false,"duration_ms":37}
{"event":"coach.selection","request_id":"85fdc7d2eaeb44938f99298c80375720","validation":"not_run","fallback_reason":"http_404"}
{"event":"llm.call","request_id":"f1ff73d1cd0846d2b1a13346d21f322c","provider_called":"ollama","outcome":"success","http_status":200,"response_received":true,"model_content_received":true,"finish_reason":"stop","duration_ms":2390,"generation_ms":247}
{"event":"coach.selection","request_id":"f1ff73d1cd0846d2b1a13346d21f322c","validation":"accepted","selected_count":4}
{"event":"coach.selection","request_id":"f0976138f4804b90ac2e4e68bc71719c","provider_called":null,"validation":"not_run","reason":"local_requested","fact_count":8}
```

## Modifications dans le prototype

- `backend/coach_diagnostics.py` · `event` écrit des événements JSON à travers le journal Uvicorn. `main.py` attribue un identifiant par requête.
- `llm_service.py` distingue absence de clé, connexion, délai, statut HTTP et décodage. `duration_ms` mesure l’aller-retour client et le décodage. `generation_ms` utilise le compteur de génération d’Ollama quand il existe.
- `coach_orchestrator.py` et `response_validator.py` consignent la raison d’un appel ignoré, le résultat de la validation, la règle de rejet et le motif du repli. Les journaux n’incluent ni clés, ni jetons, ni URL configurées, ni en-têtes, ni corps de requête ou de réponse, ni texte des exceptions.
- `tests/test_diagnostics.py` vérifie les règles, les traces et la non-divulgation d’une valeur sentinelle dans des réponses ou exceptions simulées. La suite compte 18 tests Python et 3 tests JavaScript.

Les prompts, les règles d’acceptation, les valeurs par défaut et le texte affiché par le prototype sont conservés. Les traces apparaîtront au prochain lancement d’Uvicorn au niveau `info`.

## Rejouer les six requêtes

Depuis un deuxième terminal PowerShell, après avoir lancé l’instance instrumentée selon le README. Adaptez le port si vous lancez une instance séparée.

```powershell
$fen = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
foreach ($question in 'Quelle est la meilleure séquence ?', 'Pourquoi h3 ?') {
    foreach ($provider in 'openrouter', 'ollama', 'local') {
        $body = @{start=$fen; question=$question; provider=$provider; mode='direct'} | ConvertTo-Json
        $answer = Invoke-RestMethod 'http://127.0.0.1:8765/api/coach' -Method Post `
            -ContentType 'application/json; charset=utf-8' -Body $body -TimeoutSec 35
        [pscustomobject]@{Question=$question; Fournisseur=$provider; Source=$answer.source}
    }
}
```

## Corrections proposées par priorité

1. **P1 · Ollama.** Démarrer un serveur sur l’adresse configurée, vérifier `/api/tags` puis choisir un modèle présent avec `OLLAMA_MODEL` ou installer le modèle demandé. Rejouer A et B et confirmer `validation=accepted`.
2. **P1 · NVIDIA.** Fournir `OPENROUTER_API_KEY` au processus du prototype et relancer. Rejouer A et B pour vérifier le statut réel, le contenu reçu et la validation. Un HTTP 200 seul ne suffit pas à confirmer un succès.
3. **P2 · Interface.** Afficher une raison courte et sûre à côté de `repli local`, par exemple « clé manquante », « connexion Ollama impossible » ou « réponse rejetée ». Distinguer aussi le mode guidé et les cas sans faits, où aucun appel n’est attendu.
4. **P3 · Format ou délai.** Envisager un schéma explicite pour OpenRouter si la route choisie le prend en charge et si les essais authentifiés mettent en évidence un rejet de format. Ajuster le délai uniquement si les mesures montrent des expirations réelles.
