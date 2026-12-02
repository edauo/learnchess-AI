# Essai terminal : NVIDIA Nemotron via OpenRouter

## Configuration observée

- Le projet `test/backend/llm_service.py` appelle `https://openrouter.ai/api/v1/chat/completions` pour le fournisseur non-Ollama.
- `OPENROUTER_API_KEY` est défini dans `test/.env`; sa valeur n’est jamais imprimée ni enregistrée dans les traces.
- Aucun `OPENROUTER_MODEL` explicite n’a été trouvé dans `.env`; le code prend donc son défaut `nvidia/nemotron-3.5-lightning:free`.
- Le fichier de test du coach comporte également ce défaut de modèle.

## Essai effectué

Les dix entrées comparatives existantes ont été envoyées une par une avec le même message système, `temperature=0.2` et `max_tokens=512`. Les deux positions et les cinq représentations d’entrée sont conservées dans le JSONL.

**Résultat : 0/10 réponses reçues.** Toutes les requêtes ont échoué avec `URLError: getaddrinfo failed` en environ 0,1 seconde ou moins. Cette erreur survient pendant la résolution DNS, avant la connexion HTTP et avant toute réponse d’OpenRouter/NVIDIA.

## Conclusion démontrable

- Ce test ne démontre ni un défaut de Nemotron, ni un problème de clé, ni un modèle indisponible. Aucune requête n’a atteint le service distant.
- Le blocage reproductible est l’accès DNS/réseau sortant du terminal géré vers `openrouter.ai`.
- Le contenu exact de chaque message système et utilisateur est conservé; les en-têtes et le modèle demandé sont consignés, avec le secret masqué.
- Aucun code de production ni fichier `.env` n’a été modifié.

Traces complètes : `09_TESTS_NVIDIA_NEMOTRON.jsonl`. Pour comparer réellement les modèles, il faut exécuter ces mêmes requêtes depuis un terminal qui peut résoudre et joindre `openrouter.ai`.
