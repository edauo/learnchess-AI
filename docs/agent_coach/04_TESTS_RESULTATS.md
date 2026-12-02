# Résultats des tests

La suite a exécuté **87 tests Python et 8 tests JavaScript** sous Windows. La syntaxe de `frontend/app.js` a également été vérifiée.

```powershell
cd test
.venv\Scripts\python.exe -m unittest discover -s tests -q
node --test tests/frontend.test.mjs tests/move-annotations.test.mjs
```

| Scénario | Vérification |
|---|---|
| Théorie, coup illégal | Aucun outil d’agent pour le clouage. Un coup illégal est refusé avant toute recherche. |
| Position, comparaison, suivi | Deux recherches pour comparer `h3` et `Cf5`, puis examiner une réponse. Répéter la comparaison réutilise son résultat. |
| Menace | La validation refuse de citer une ligne de simulation sans signaler la modification du trait. |
| Stratégie, désaccord, relance | Le modèle simulé reçoit le sujet et l’échange précédent. La relance « Et si je joue ça ? » reprend un candidat identifié et vérifie le FEN après son coup. |
| Indice sans solution | L’agent ne reçoit pas la solution. La réponse de l’API Analyse est dépourvue de ligne si le coach est en mode indice. |
| Outils inconnus, arguments invalides, boucle | Les demandes sont filtrées, consomment leur budget et permettent un secours déterministe. |
| Mode natif et incompatibilité | La réponse d’outil est renvoyée avec son identifiant au protocole natif simulé. Un refus de format bascule sur le JSON. |
| Fournisseur indisponible | Le code de l’erreur d’origine est conservé. |
| Position obsolète | Annulation du travail après déconnexion et rejet côté interface des anciennes révisions. |
| Stockfish réel | Même profondeur pour les candidats, SAN rejouable, cache indépendant de l’ordre des racines et de la position suivante. |

## Fournisseurs réels

- **Ollama** a renvoyé une erreur de connexion sur l’adresse configurée. L’interrogation des capacités et la génération sont donc restées indisponibles.
- **NVIDIA via OpenRouter**. Les métadonnées ont annoncé le support natif pour le modèle configuré. OpenRouter a renvoyé HTTP 429 sur l’appel de génération. La capacité annoncée et le succès d’une conversation outillée sont deux vérifications distinctes.
- **Stockfish**. Les deux recherches de la comparaison ont abouti. Voir [la sortie moteur](05_COMPARAISON_AVANT_APRES.md).
