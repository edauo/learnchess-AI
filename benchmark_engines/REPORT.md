# Rapport — benchmark moteurs et LLM

## Résultats observés

Positions: 10. Analyses Stockfish terminées: 10/10.
Générations LLM terminées: 93 / 120 tentatives.

| Moteur | Analyses disponibles | Version/configuration |
|---|---:|---|
| stockfish | 10/10 | Stockfish 19 |
| lc0 | 1/10 | Lc0 v0.32.1 |
| maia | 10/10 | Maia3 |

| Condition LLM | Réponses terminées | Tentatives |
|---|---:|---:|
| stockfish | 30 | 30 |
| lc0 | 3 | 30 |
| maia | 30 | 30 |
| stockfish_plus_maia | 30 | 30 |

## Sorties observées par position

| Position | Stockfish (UCI) | Évaluation (cp, perspective moteur) | Lc0 | Maia |
|---|---|---:|---|---|
| P01_OPENING_DEVELOPMENT | e2e4 | 27 | indisponible | disponible |
| P02_FORK | b5d6 | -17 | indisponible | disponible |
| P03_PIN | g5e3 | -808 | indisponible | disponible |
| P04_HANGING_PIECE | d1d5 | 696 | indisponible | disponible |
| P05_DEFENSE | f2f3 | 881 | indisponible | disponible |
| P06_OFFENSIVE_MOVE | e2e8 | 1225 | disponible | disponible |
| P07_POSITIONAL_IMPROVEMENT | d2d3 | 1028 | indisponible | disponible |
| P08_BLUNDER | b2b3 | 535 | indisponible | disponible |
| P09_ENDGAME | e6d6 | 639 | indisponible | disponible |
| P10_CANDIDATE_COMPARISON | e1g1 | 7 | indisponible | disponible |

## Limites et interprétation

Ollama / modèle `qwen2.5:3b`: aucune génération terminée. Les métadonnées du modèle ne sont pas confirmées par le serveur.

Les réponses ne sont ni corrigées ni notées automatiquement. La légalité des variantes est contrôlée par python-chess si installé; les conclusions pédagogiques, la pertinence, le naturel et l'identification finale d'hallucinations demandent une revue humaine appuyée sur la position et la sortie UCI.

Un coup proposé par Maia est une tendance de décision humaine, pas une preuve d'optimalité. Pour la condition mixte, Stockfish apporte le repère tactique et Maia un indicateur de choix humain. Les scores moteur et recherches CPU ne sont pas assimilés à une vérité absolue.

## Hypothèses à vérifier

Aucune hallucination n'a pu être identifiée dans cette exécution, car aucune réponse LLM n'a été générée. Ce constat ne signifie pas qu'il n'y en aurait pas. Le fichier `HALLUCINATIONS.md` contient le registre vide à compléter avec preuves lorsque les réponses existeront.

Toute différence éventuelle de qualité entre conditions reste une hypothèse jusqu'à notation à l'aveugle des réponses complètes et examen des affirmations contre les positions et preuves moteur.

## Évaluation humaine

Attribuer une note de 0 à 5 à chaque critère dans `comparison.csv`; le score pondéré sur 100 vaut 7×exactitude + 5×hallucinations + 4×pédagogie + 2×pertinence + 2×naturel (notes sur 5). Consigner chaque hallucination avec citation exacte, FEN, affirmation réfutée et preuve dans ce rapport après revue.
