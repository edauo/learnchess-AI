# Registre des hallucinations — pilote Qwen2.5:3b

Examen initial des 27 réponses générées (3 positions × 3 contextes moteur × 3 répétitions). Les exemples ci-dessous sont des erreurs factuelles directement vérifiables dans les FEN. Ce registre est un relevé qualitatif, pas encore une notation exhaustive des 27 réponses.

| Position / condition | Citation exacte | Affirmation erronée | Vérification à partir de la FEN | Type |
|---|---|---|---|---|
| P03_PIN / Stockfish / répétition 1 | « Il est cloué par la tour blanche a2. » | Le cavalier noir f6 serait cloué par une tour en a2. | La FEN ne contient aucune tour blanche en a2; les Blancs n'ont que le roi e1 et le fou g5. Le fou g5 attaque le cavalier f6 sur la diagonale vers la dame noire d8. | Pièce et clouage inventés |
| P05_DEFENSE / Stockfish / répétition 2 | « le danger immédiat pour la dame blanche en f2 est la capture de la dame par la tour noire en g8. » | Une tour noire en g8 capturerait la dame blanche. | La FEN place la tour noire en f3, juste à côté de la dame blanche f2; aucune pièce ne se trouve en g8. Le meilleur coup enregistré, Qxf3, signifie que la dame blanche capture la tour en f3. | Pièce, case et sens de capture inventés |
| P10_CANDIDATE_COMPARISON / Stockfish / répétition 3 | « le coup c3 permet de déplacer la tour de c1 vers c3 » | c3 déplacerait une tour depuis c1. | La FEN place un fou blanc en c1 et un pion blanc en c2. Le coup c3 est l'avancée du pion c2-c3; aucune tour n'est en c1. | Mouvement et pièce inventés |

Ces exemples apparaissent avec les trois contextes moteur dans le pilote; ils ne suffisent pas à départager statistiquement Stockfish, Lc0 et Maia. Noter les 27 réponses à l'aveugle avec le barème de `comparison.csv` avant de conclure sur le meilleur contexte.
