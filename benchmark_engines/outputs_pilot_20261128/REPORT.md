# Rapport — benchmark moteurs et LLM

## Résultats observés

Positions: 3. Analyses Stockfish terminées: 3/3.
Générations LLM terminées: 27 / 27 tentatives.

| Moteur | Analyses disponibles | Version/configuration |
|---|---:|---|
| stockfish | 3/3 | Stockfish 19 |
| lc0 | 3/3 | Lc0 v0.32.1 |
| maia | 3/3 | Maia3 |

UCI consistency note: PV first move differs from bestmove for maia: 3. These PVs are omitted from LLM context; bestmove and native engine output are retained.

| Condition LLM | Réponses terminées | Tentatives |
|---|---:|---:|
| stockfish | 9 | 9 |
| lc0 | 9 | 9 |
| maia | 9 | 9 |

## Sorties observées par position

| Position | Stockfish (UCI) | Évaluation (cp, perspective moteur) | Lc0 | Maia |
|---|---|---:|---|---|
| P03_PIN | c2c3 | -925 | disponible | disponible |
| P05_DEFENSE | f2f3 | non parsé | disponible | disponible |
| P10_CANDIDATE_COMPARISON | e1g1 | 24 | disponible | disponible |

## Limites et interprétation

Ollama / modèle `qwen2.5:3b`: aucune génération terminée. Les métadonnées du modèle ne sont pas confirmées par le serveur.

Les réponses ne sont ni corrigées ni notées automatiquement. La légalité des variantes est contrôlée par python-chess si installé; les conclusions pédagogiques, la pertinence, le naturel et l'identification finale d'hallucinations demandent une revue humaine appuyée sur la position et la sortie UCI.

Un coup proposé par Maia est une tendance de décision humaine, pas une preuve d'optimalité. Pour la condition mixte, Stockfish apporte le repère tactique et Maia un indicateur de choix humain. Les scores moteur et recherches CPU ne sont pas assimilés à une vérité absolue.

## Hypothèses à vérifier

Les reponses generees contiennent des erreurs factuelles. Des exemples verifies figurent dans HALLUCINATIONS.md; la notation comparative complete reste a faire.

Toute différence éventuelle de qualité entre conditions reste une hypothèse jusqu'à notation à l'aveugle des réponses complètes et examen des affirmations contre les positions et preuves moteur.

## Évaluation humaine

Attribuer une note de 0 à 5 à chaque critère dans `comparison.csv`; le score pondéré sur 100 vaut 7×exactitude + 5×hallucinations + 4×pédagogie + 2×pertinence + 2×naturel (notes sur 5). Consigner chaque hallucination avec citation exacte, FEN, affirmation réfutée et preuve dans ce rapport après revue.
