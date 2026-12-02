# Correction de connexion Ollama — 22 novembre 2026

## Cause racine démontrée

Le backend charge `test/.env` au démarrage avec `load_config` ; les variables déjà présentes dans le processus gardent la priorité. L’environnement de reproduction n’avait aucune variable Ollama héritée. Le fichier configurait :

- `OLLAMA_URL=http://127.0.0.1:11435`
- `OLLAMA_MODEL=qwen3:0.6b`

Or seul `127.0.0.1:11434` écoutait. Son catalogue contenait `qwen2.5:3b`, pas `qwen3:0.6b`.

| Reproduction | Résultat réel |
|---|---|
| Serveur de l’application, POST `/api/coach`, provider=ollama, avant correction | `ConnectError`, « Impossible de joindre Ollama » |
| Fonction `llm_service.complete`, configuration chargée du .env | `ConnectError` en 2,04 s sur 11435 |
| Même fonction, client HTTPX et paramètres, port corrigé mais ancien modèle | HTTP 404, `ollama_model_missing` |
| Même fonction, port 11434 et modèle qwen2.5:3b | HTTP 200 avec contenu généré en 6,23 s |

La cause est donc une **configuration locale obsolète : mauvais port puis modèle absent**. Le chargement du .env fonctionne ; il ne fallait pas remplacer son mécanisme. HTTPX utilisait déjà `trust_env=False` pour Ollama ; aucun proxy n’était présent dans l’environnement inspecté. Aucun changement de proxy, timeout, options de génération ou protocole n’a été nécessaire.

## Fichiers modifiés pour cette correction

| Fichier | Changement |
|---|---|
| `.env` | Seulement les deux réglages Ollama : port 11434 et modèle qwen2.5:3b ; autres valeurs conservées |
| `backend/llm_service.py` | Diagnostics du modèle demandé, hôte/port locaux, chemin, politique de proxy et catégorie d’erreur ; nom de modèle filtré pour éviter toute divulgation |
| `backend/provider_status.py` | Catégories réseau, timeout, HTTP, configuration, réponse inexploitable et validation ; un rejet indique que le fournisseur a répondu, pas une connexion impossible |
| `tests/test_diagnostics.py` | Non-régression du chargement du .env et des paramètres transmis ; catégories d’erreur ; distinction réponse reçue/validation rejetée ; intégration réelle optionnelle |
| `docs/CORRECTION_CONNEXION_OLLAMA.md` | Ce rapport |

Aucun changement du moteur, du RAG, des agents, du frontend, des validateurs échiquéens, du jeu ou de l’historique. Les modifications partielles issues du jalon précédent interrompu n’ont pas été reprises ni présentées comme achevées par cette intervention.

Les codes et le statut public existants sont conservés pour compatibilité. `error_category` est additionnel. Exemples : `ConnectError/network`, `ReadTimeout/timeout`, `ollama_model_missing/http`, `position_answer_length/validation`. Les journaux conservent le statut HTTP et `model_content_received`, ce qui distingue une réponse reçue d’une absence de connexion. Ils n’affichent ni clés, ni en-têtes, ni corps de requête, ni configuration complète.

## Intégration réelle concluante

Seul le backend `test` identifié sur **8765** a été redémarré pour relire le .env. Requête réelle :

```json
{"question":"Qu’est-ce qu’un clouage ?","provider":"ollama","mode":"direct"}
```

Résultat du serveur actif : HTTP 200 en **6,34 s**, `provider_called=ollama`, `provider_used=ollama`, `model=qwen2.5:3b`, `status=ok`. Le journal correspondant confirme :

```json
{"event":"llm.attempt","model_requested":"qwen2.5:3b","endpoint_host":"127.0.0.1","endpoint_port":11434,"endpoint_path":"/api/chat","trust_env":false,"task":"general"}
{"event":"llm.call","outcome":"success","http_status":200,"response_received":true,"model_content_received":true,"finish_reason":"stop","duration_ms":6309}
{"event":"coach.result","source":"ollama","status":"ok"}
```

Un test automatisé a ensuite exercé le véritable `/api/coach` dans FastAPI, avec chargement du .env, client HTTPX et Ollama réels, sans simulation de transport ni de modèle. Seules ses bases de jeu/bilan étaient temporaires. Résultat : HTTP Ollama 200, contenu généré reçu, modèle demandé/rapporté `qwen2.5:3b`, `trust_env=false`, **8311 ms**, statut coach `ok`.

## Tests

- Suite diagnostic avec intégration réelle activée : **10 tests réussis, aucun échec, aucun ignoré**. Elle couvre réseau, timeout, statut HTTP, contenu inexploitable et rejet de validation après réponse HTTP 200.
- Régression complète : **150 tests découverts, 147 réussis, 0 échec, 3 ignorés**. Les trois tests réels sont sur activation explicite : deux tests multi-agents hors périmètre et ce test Ollama, exécuté séparément avec succès.
- Rejet de validation simulé après réception HTTP 200 : `error_category=validation`, message « Ollama a répondu… rejetée… », jamais « Impossible de joindre Ollama ».

Depuis `test` :

```powershell
# Diagnostic + intégration réelle, utilise le .env courant
$env:LEARNCHESS_LIVE_OLLAMA='1'
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_diagnostics.py -v
Remove-Item Env:LEARNCHESS_LIVE_OLLAMA

# Régression ordinaire, sans appels externes automatiques des tests optionnels
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -q
```

## Limites restantes

Le test conclut sur la **connexion, la génération reçue et le chemin du coach**, pas sur la justesse pédagogique de chaque texte du modèle. Les validateurs et les agents n’ont pas été modifiés pour cette tâche. La qualité échiquéenne peut encore nécessiter des travaux distincts.

Une variable Ollama explicitement définie dans le processus prime toujours sur le .env. Après une modification de configuration, le serveur doit être redémarré. Cette priorité a été conservée volontairement ; aucune découverte automatique ou substitution silencieuse de modèle/port n’a été ajoutée.
