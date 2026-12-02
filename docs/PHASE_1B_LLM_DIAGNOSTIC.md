# Phase 1B · Ollama et NVIDIA via OpenRouter

## Causes identifiées

Dans l’environnement d’exécution de l’audit, aucun processus n’écoutait sur `127.0.0.1:11434` lors du relevé. Aucun `.env` n’était présent dans `test`. Les environnements de processus, utilisateur et machine inspectés ne contenaient pas de clé OpenRouter. Ces observations ne déterminent pas la configuration d’un autre processus Windows, d’un autre compte ou du serveur qui ouvre habituellement le prototype.

Ollama est disponible sous forme portable dans le dossier voisin. Sur un serveur isolé lancé avec une copie temporaire du modèle existant, `/api/version` a répondu avec **0.40.11**, et `/api/tags` a listé **qwen3:0.6b**. Le modèle par défaut du prototype, `qwen2.5:3b`, a déclenché `ollama_model_missing`. Avec `qwen3:0.6b`, la requête minimale à `/api/chat` a obtenu HTTP 200 et du texte. Une requête à `/api/coach` a ensuite rendu un texte de ce modèle, avec `provider_used=ollama`, `model=qwen3:0.6b` et `status=ok`. Le modèle a expliqué l’activité des pièces alors que la question lui demandait d’en nommer une. L’essai établit la provenance de la génération. [API de génération Ollama](https://docs.ollama.com/api/chat) · [Liste des modèles Ollama](https://docs.ollama.com/api/tags)

OpenRouter n’a fait l’objet d’aucune génération réelle. Sans clé, le backend renvoie `openrouter_key_missing` avant l’appel HTTP. Le modèle NVIDIA configuré a été conservé. La route `https://openrouter.ai/api/v1/chat/completions`, l’en-tête Bearer, le nom du modèle, les messages et l’interprétation de la réponse ont été vérifiés par simulation. Aucun appel susceptible de coûter de l’argent n’a été effectué. [Erreurs OpenRouter](https://openrouter.ai/docs/api/reference/errors-and-debugging) · [Fiche du modèle configuré](https://openrouter.ai/nvidia/nemotron-3.5-lightning:free)

Le basculement silencieux venait des branches de l’orchestrateur qui calculaient une réponse locale après une erreur de transport ou de validation. L’API exposait ce texte comme une réponse de chat normale avec l’étiquette `repli local`.

## Corrections

- `backend/llm_service.py` valide la configuration, distingue connexion, délai, modèle Ollama absent, HTTP et décodage, et recueille le modèle déclaré dans la réponse. Le délai par opération HTTP reste de 25 s par défaut et peut être ajusté par fournisseur. Les diagnostics d’erreur utilisent des codes et des messages prédéfinis sans reproduire les corps d’erreur, les en-têtes ou les clés. Les paramètres pédagogiques et formats de génération restent les mêmes.
- `backend/coach_orchestrator.py` transmet la cause du repli au contrat HTTP. `backend/provider_status.py` et `backend/main.py` exposent le fournisseur demandé, l’appel tenté, le fournisseur utilisé, le modèle déclaré et le statut. Si la génération échoue, l’API répond avec `status=provider_error` et aucun texte issu du repli. Si le fournisseur omet le modèle, il reste non indiqué. Les vérifications qui relèvent directement des règles gardent leur réponse locale, avec provenance distincte.
- `frontend/app.js` et `frontend/provider.mjs` affichent l’erreur et les boutons **Réessayer** et **Utiliser l’analyse locale**. Le second bouton soumet explicitement la même demande en mode local. Un échec n’est pas ajouté à l’historique transmis au modèle. Une action proposée pour un contexte devenu ancien est bloquée.
- `.env.example` documente les délais. `README.md`, `tests/test_diagnostics.py` et `tests/frontend.test.mjs` documentent ou vérifient le nouveau contrat. Aucun réglage Windows global ni fichier du projet principal n’a été changé. Le serveur de test a été arrêté après l’essai.

## Tests

| Cas | Résultat automatisé |
| --- | --- |
| T01 Ollama disponible | Transport simulé, réponse acceptée et attribuée à Ollama. |
| T02 Ollama arrêté | `ConnectError`, message explicite, aucun texte local rendu. |
| T03 Modèle Ollama absent | HTTP 404 avec erreur de modèle, code `ollama_model_missing`. |
| T04 NVIDIA avec clé valide | HTTP 200 simulé, en-tête et route vérifiés, réponse du modèle affichée. |
| T05 Clé absente | `openrouter_key_missing`, zéro appel HTTP. |
| T06 Clé invalide | HTTP 401 simulé, erreur d’authentification. |
| T07 Quota | HTTP 429 simulé, erreur de limite. HTTP 402 distingué pour le crédit ou plafond de dépense. |
| T08 Timeout | Délai de lecture simulé, puis nouvel appel réussi. |
| T09 Repli explicite | Aucune réponse locale dans l’erreur. Une demande distincte en Analyse locale produit la réponse déterministe. |
| T10 Provenance | Fournisseur et modèle déclaré contrôlés par l’API et par le test du libellé d’interface. |

Les 45 tests Python et les 4 tests JavaScript ont réussi. Les essais automatisés utilisent des transports simulés pour les fournisseurs. Les deux boutons sont vérifiés par lecture de leur gestionnaire et contrôle de syntaxe, sans parcours navigateur automatisé. Les résultats réels Ollama concernent la configuration isolée testée. Le modèle téléchargé par défaut sur le profil Windows de l’utilisateur peut être différent.

## Vérifier sur Windows

Depuis `test`, copiez `.env.example` vers `.env` si le fichier n’existe pas. Une variable d’environnement déjà présente dans le processus prévaut sur le fichier. Redémarrez le backend après un changement.

**Ollama.** Lancez l’application Ollama ou `ollama serve` si aucun serveur n’écoute. Dans un autre terminal, vérifiez les modèles et l’adresse configurée.

```powershell
ollama list
(Invoke-RestMethod 'http://127.0.0.1:11434/api/tags').models | Select-Object name
```

Dans `.env`, renseignez `OLLAMA_URL` avec l’adresse du serveur et `OLLAMA_MODEL` avec le nom exact d’un modèle de conversation listé. `qwen3:0.6b` est le modèle utilisé pendant l’essai isolé. Vous pouvez lancer une génération minimale sans historique ni FEN.

```powershell
$model = 'qwen3:0.6b' # Remplacer par le nom effectivement listé.
$body = @{model=$model; stream=$false; messages=@(@{role='user'; content='Name one chess piece.'})} | ConvertTo-Json -Depth 5
$result = Invoke-RestMethod 'http://127.0.0.1:11434/api/chat' -Method Post -ContentType 'application/json' -Body $body -TimeoutSec 30
$result.model
$result.message.content
```

**NVIDIA.** Renseignez `OPENROUTER_API_KEY` dans le `.env` ignoré par Git. Conservez `OPENROUTER_MODEL` sur le modèle voulu. Ne copiez pas la clé dans un rapport ou dans une commande de diagnostic affichée. Avant une génération, vérifiez les conditions et limites de la route sur votre compte. Une fois l’appel autorisé, sélectionnez NVIDIA et posez une question générale d’échecs. Le nom du modèle retourné par le fournisseur apparaît à côté de NVIDIA après une réponse acceptée.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
```

| Fournisseur | Configuration | Test simulé | Test réel | Statut |
| --- | --- | --- | --- | --- |
| Ollama | Adresse et modèle réglables dans `.env`. Serveur isolé avec `qwen3:0.6b` testé. | Succès, connexion, modèle absent, timeout et provenance vérifiés | Génération directe et via le coach confirmées | Validé dans la configuration isolée. Choisir un modèle installé dans l’instance Windows utilisée. |
| NVIDIA/OpenRouter | Clé requise. Modèle configuré conservé. | Succès HTTP, clé absente ou invalide, crédit, quota et provenance vérifiés | Aucun appel authentifié | En attente de configuration et d’un essai autorisé. |
