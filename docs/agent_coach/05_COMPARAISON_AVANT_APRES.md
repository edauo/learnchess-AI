# Comparaison avant et après

L’ancien coach pouvait expliquer les faits que l’orchestrateur sélectionnait. Le modèle recevait l’analyse préparée, sans possibilité de demander une réponse adverse supplémentaire. Les essais du jalon précédent documentent ce comportement, notamment la mention française de `Cf5` et la difficulté avec les relances. [Comparatif antérieur](../llm_freedom/04_COMPARAISON_AVANT_APRES.md).

Avec le nouvel agent, une requête telle que « Pourquoi h3 est-il moins intéressant que Cf5 ? » accepte les deux coups comme candidats à la même racine. Le test simulé a fait demander au modèle le contexte, la comparaison et l’examen d’une réponse. Il a également fait répéter la comparaison et vérifié qu’une seule recherche moteur lui était consacrée. Le nombre d’étapes dépend du modèle et de la question.

## Résultats Stockfish observés

FEN `r1bqk2r/ppppbppp/2n2n2/4p3/4P2N/6P1/PPPP1P1P/RNBQKB1R w KQkq - 3 5`, profondeur maximale 12 et 0,3 seconde par recherche. Les deux variantes comparées ont atteint la profondeur 12.

| Candidat | Centipions côté blanc | Début de la variante |
|---|---:|---|
| `5. Cf5` | −93 | `5… d5 6. Cxg7+ Rf8` |
| `5. h3` | −295 | `5… Cxe4 6. d3 Cd6` |

La ligne issue de `h3` montre une prise du pion e4. Après `Cf5`, le cavalier attaque le fou e7 et le pion g7. Une deuxième recherche depuis la position après `Cf5` a retrouvé `…d5` comme première réponse à sa profondeur. L’écart mesuré est de 202 centipions pour les Blancs dans cette recherche. Ces lignes illustrent des conséquences différentes, sans établir qu’une seule cause explique l’écart.

Le tableau est un résultat réel du moteur. La conversation en plusieurs étapes a été simulée dans les tests de l’agent. Aucun texte final issu d’une conversation outillée avec les fournisseurs configurés n’a été observé pendant ce jalon. [État des fournisseurs](04_TESTS_RESULTATS.md)
