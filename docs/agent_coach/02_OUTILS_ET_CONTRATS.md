# Outils et contrats

Les outils positionnels acceptent `reference` (`current` ou `before_last`) et `after` (zéro à trois demi-coups en SAN ou UCI). La racine est toujours reconstruite à partir de la partie du serveur. Le backend refuse les FEN fournis comme arguments, les clés inconnues, les types incorrects et les coups illégaux dans `after`. Les erreurs d’un candidat sont retournées sous forme de statut et ne déclenchent pas Stockfish.

| Outil | Champs propres | Résultat |
|---|---|---|
| `get_position_context` | Aucun | FEN, trait, statut, matériel, pièces, historique récent, coups légaux et observations de structure. |
| `analyze_position` | `count` de 1 à 3 | Preuves Stockfish, lignes légales, profondeur, centipions côté blanc ou distance de mat. |
| `analyze_candidate_move` | `move` | Légalité, référence libre, preuve du coup et suite adverse, événements vérifiés. Le résultat signale un écart de profondeur. |
| `compare_moves` | `moves` de deux ou trois coups distincts | Un lot MultiPV restreint aux candidats, tiré de la même profondeur complète. Écarts en centipions pour le camp au trait si tous les scores sont numériques. Les mats gardent leur signe, leur camp et leur distance. |
| `detect_threats` | `side` parmi `opponent`, `to_move`, `white` et `black` | Attaques géométriques, prises légales, mats en un, lignes calculées. Quand le passage fictif du trait révèle un mat immédiat, liste des coups qui l’évitent. Pour les autres menaces, une défense proposée peut être examinée avec `analyze_position.after`. |
| `retrieve_chess_knowledge` | `query` (2 à 180 caractères) | Jusqu’à deux extraits, leurs références et le score brut de pertinence de la recherche. Un FEN d’exemple reste indépendant de la partie. |

En mode JSON, une décision ressemble à `{"tool":"compare_moves","arguments":{"moves":["h3","Cf5"]}}`. La réponse finale utilise `{"tool":"final","answer":"…"}`. Les adaptateurs natifs transportent le même contrat d’arguments. En mode natif, la réponse finale contient seulement la clé `answer`.

Chaque ligne vérifiée possède une référence locale à la demande, par exemple `[[e1]]`. Le texte peut l’utiliser pour justifier un fait concret. Ces marqueurs, les arguments d’outils et les journaux ne font pas partie de la réponse affichée.
