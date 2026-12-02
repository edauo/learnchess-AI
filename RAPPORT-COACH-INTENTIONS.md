# Diagnostic et correction du coach conversationnel

## Diagnostic avant modification

Le 14 novembre 2026, les cinq questions ont été posées en mode automatique, en Analyse locale, sur le même FEN. Stockfish était limité à la profondeur 13 et à 0,35 s par recherche.

```text
r1bqkbnr/ppp2ppp/2n5/3p4/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 0 3
```

`conversation.scope` classait les questions sur une faille et un plan parmi les questions générales. Le coach ignorait donc l’échiquier pour ces deux cas. `coach_orchestrator.intent` classait `a3` et `h3` comme le même type de demande dès qu’un coup était repéré. Les deux cas déclenchaient une recherche libre puis une recherche imposant le coup. La réponse affichait déjà l’essentiel de la variante et les scores avant que le modèle puisse choisir les faits à mettre en avant. Le modèle recevait la question et les faits, sans intention explicite ni FEN. Sa marge d’action se limitait à réordonner des faits et choisir un style.

Les traces distinguent trois situations.

| Essai | Preuve | Résultat |
| --- | --- | --- |
| Ollama, requête réelle vers la machine locale | `llm.call` avec `ConnectError`, aucune réponse reçue, 2 166 ms | Repli avant validation |
| OpenRouter, sans clé dans l’environnement de diagnostic | `openrouter_key_missing`, aucun appel HTTP | Repli avant validation |
| Ollama, contenu simulé `{"facts":[0,0],"style":0}` | `duplicate_fact_ids` | Repli après rejet du validateur |
| Analyse locale | `local_requested` | Source `local`, aucun fournisseur demandé |

Ces observations concernent l’environnement de test. Elles n’établissent pas la fréquence des causes sur une autre instance. Une réponse NVIDIA authentifiée n’a pas été observée.

## Avant et après, sur le même FEN

Les extraits ci-dessous reprennent les observations des deux essais avec Stockfish local. Les scores et les suites peuvent varier avec le budget et l’état du moteur.

| Question | Avant | Après | Recherches avant → après |
| --- | --- | --- | --- |
| Vois-tu une faille pour les Blancs ? | Message sur les limites de l’Analyse locale. | Le pion e4 est sans défense directe et attaqué depuis d5. La possibilité d’une prise dépend du trait et des réponses. | 0 → 0 |
| Pourquoi le meilleur coup est-il a3 ? | Stockfish préfère `exd5`, puis longue variante imposant `a3` et deux évaluations. | Le moteur préfère `exd5`. Le test de `a3` montre `…dxe4`, qui prend le pion et crée une seconde cible en f3. | 2 → 2 |
| Que se passe-t-il si je joue h3 ? | Comparaison à `exd5`, longue variante et deux évaluations. | Recherche directement après `h3`. La réponse `…dxe4` prend le pion e4 et attaque f3. Exemple court avec `Nh2`. | 2 → 1 |
| Quel plan conseillerais-tu aux Noirs ? | Fiche générique « Plans d’attaque ». | Maintenir la pression de d5 sur e4. Le plan dépend du prochain coup des Blancs, qui ont le trait. | 0 → 0 |
| Quelle est la meilleure séquence ? | Suite de référence et score. | Suite de référence limitée à six demi-coups par défaut. L’exemple relevé commence par `3. exd5 Qxd5 4. Be2 Bg4`. | 1 → 1 |

La suite relevée après correction a utilisé quatre recherches, contre cinq avant. Une demande portant sur une variante fournie lance le moteur depuis la position atteinte après cette variante. Une comparaison explicite de deux coups les analyse depuis la même position.

## Fichiers et validation

- `backend/coach_intent.py` distingue les demandes de faiblesse, plan, conséquence, comparaison et alternative. Il extrait le camp et le niveau de détail. L’orchestrateur réutilise les coups du contexte conversationnel lorsque la question y fait explicitement référence.
- `backend/targeted_analysis.py` examine les pions attaqués ou isolés, la pression centrale et les conséquences du premier coup calculé. Une attaque géométrique seule ne démontre ni une prise légale ni un gain forcé.
- `backend/coach_orchestrator.py` prépare une réponse ciblée avant d’appeler le fournisseur. `backend/llm_service.py` lui transmet la question, le FEN analysé, le FEN affiché, l’intention, le camp, le contexte et les preuves autorisées. Le modèle sélectionne et ordonne ces preuves. La formulation factuelle reste contrôlée par le serveur.
- Le validateur conserve le rejeu légal des variantes. Un identifiant de preuve dupliqué, hors plage ou d’un type incorrect déclenche au plus une nouvelle tentative, avec la règle concernée. Le repli rend la même réponse ciblée à partir des preuves vérifiées. Le champ API `fallback_reason` et les journaux indiquent la cause.
- Le navigateur continue d’exiger une révision et un FEN identiques avant d’afficher une réponse. Le suivi conversationnel est remis à zéro lors d’un changement de position.

## Limites

Le routage repose sur des formulations reconnues. Le diagnostic structurel couvre surtout les pions et la pression centrale. Le plan proposé est une piste liée à l’échiquier et son exécution dépend de la réponse adverse. Une menace évaluée en simulant un changement de trait est indiquée comme hypothétique. Les fournisseurs peuvent être testés par simulation, mais la qualité des générations authentifiées sur les cinq questions reste à mesurer. Le prototype réutilise les fonctionnalités documentaires existantes et le contexte de la session en cours.
