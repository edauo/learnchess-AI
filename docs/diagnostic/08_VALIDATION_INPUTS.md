# Comparaison des formats d’entrée proposés à Qwen

## Résultat

Dix paquets de test ont été préparés : cinq formes d’entrée appliquées à deux positions. Les prompts de production, validateurs, routage et interface n’ont pas été modifiés.

## Références

- **Caro-Kann, `e5`** : preuve réelle de la campagne Ollama du 22 novembre 2026; Stockfish classe `e5` premier à profondeur 17, score +28 centipions du point de vue des Blancs. Variante enregistrée : `3. e5 Bf5 4. Be2 e6 5. Nf3 c5`.
- **Mat en un, `Qg7#`** : trace UCI S02, profondeur 8, `score mate 1`, `bestmove g6g7`.

## Vérifications exécutées

Avec `python-chess 1.11.2` du venv : FEN valides; coups de référence légaux; ligne Caro-Kann rejouable et SAN conforme aux UCI; après e5 le pion est en e5 et attaque d6/f6; après Qg7# le roi est mat et aucun coup légal ne reste. Les candidats de contraste Nf3 et Qf7 sont légaux. Aucune évaluation comparative alternative n’a été ajoutée.

**10/10 paquets passent les contrôles déterministes.** Cela valide la cohérence des entrées, pas la qualité des réponses Qwen.

## Variantes

1. Faits minimaux explicites.
2. JSON typé séparant preuves et inconnues.
3. Résumé naturel avec limites des inférences.
4. Variante principale annotée par demi-coup.
5. Comparaison avec un candidat légal, sans prétendre qu’il est moins bon faute de score comparatif.

## État des appels Qwen

Les champs de sortie LLM restent vides et chaque paquet est marqué `pending_qwen_access`. Le terminal géré bloque l’accès socket local à Ollama; aucun résultat de génération n’est donc attribué à ces formats. Il faudra les exécuter sur Qwen avec modèle et paramètres identiques, puis répéter chaque cas (idéalement trois fois) pour mesurer la variabilité.

Données détaillées : `07_VARIANTES_INPUT_QWEN.jsonl`.
