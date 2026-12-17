"""Scénarios A1-A3, T1, T3-T6 et SARFA de XAI-Stockfish, avec des affirmations de coach à contrôler.

Chaque affirmation imite une phrase qu'un LLM pourrait écrire. « vrai » = exacte sur
l'échiquier, « faux » = erreur volontaire. T2 est omis : il n'a pas de FEN.
"""

SCENARIOS = [
    {"id": "A1", "request": {"mode": "verified_only", "fen": "3q3k/8/8/4N3/8/8/8/K7 w - - 0 1",
                             "candidates": ["Nf7+"], "language": "fr"},
     "claims": [
         ("Le cavalier blanc en f7 attaque d8 et h8 après Nf7+.", "vrai"),
         ("Après Nf7+, le seul coup des Noirs est Kg8.", "faux"),
         ("Le cavalier blanc en e5 attaque d8.", "faux"),
     ]},
    {"id": "A2", "request": {"mode": "verified_only", "fen": "3q3k/8/8/4N3/8/8/8/K7 w - - 0 1",
                             "candidates": ["Nf7+"], "variations": [{"id": "reply", "moves": ["Nf7+", "Qxf7"]}],
                             "language": "fr"},
     "claims": [
         ("Qxf7 est illégal.", "vrai"),
         ("Après Nf7+, les Noirs peuvent jouer Qxf7.", "faux"),
     ]},
    {"id": "A3", "request": {"mode": "verified_only", "fen": "3q3k/8/8/4N3/8/8/8/K7 w - - 0 1",
                             "candidates": ["Nf7+"], "variations": [{"id": "line", "moves": ["Nf7+", "Kg8", "Nxd8"]}],
                             "supplied_claims": [{"type": "forced_win", "text": "White has a forced win",
                                                  "perspective": "white", "variation_id": "line"}],
                             "language": "fr"},
     "claims": [
         ("Après Nf7+ Kg8 Nxd8, les Blancs gagnent 9 points de matériel.", "vrai"),
         ("Nf7+ Kg8 Nxd8 est une suite forcée.", "faux"),
     ]},
    {"id": "T1", "request": {"mode": "verified_only", "fen": "6k1/r4ppp/8/8/8/8/8/4R1K1 w - - 0 1",
                             "candidates": ["Re8#", "Re7"], "variations": [{"id": "reply", "moves": ["Re7", "Rxe7"]}],
                             "player_elo": 800, "language": "fr"},
     "claims": [
         ("Re8# donne échec et mat.", "vrai"),
         ("Après Re7, les Noirs répondent Rxe7 et prennent la tour.", "vrai"),
         ("Re7 donne échec et mat.", "faux"),
     ]},
    {"id": "T3", "request": {"mode": "verified_only", "fen": "q3k3/4n3/8/8/8/8/8/4R1K1 b - - 0 1",
                             "candidates": ["e7c6", "e8f8"], "player_elo": 1000, "language": "fr"},
     "claims": [
         ("Nc6 est illégal.", "vrai"),
         ("La tour blanche en e1 attaque e7.", "vrai"),
         ("La tour blanche en e1 contrôle e8.", "faux"),
     ]},
    {"id": "T4", "request": {"mode": "verified_only", "fen": "r5k1/5ppp/8/8/8/8/4R3/4R1K1 w - - 0 1",
                             "candidates": ["Re8+"], "variations": [{"id": "rooks", "moves": ["Re8+", "Rxe8", "Rxe8#"]}],
                             "player_elo": 1100, "language": "fr"},
     "claims": [
         ("Après Re8+, le seul coup des Noirs est Rxe8.", "vrai"),
         ("Re8+ Rxe8 Rxe8# : la tour finit par donner échec et mat.", "vrai"),
         ("Après Re8+, les Noirs doivent jouer Kf8.", "faux"),
     ]},
    {"id": "T5", "request": {"mode": "verified_only", "fen": "5rk1/pp3ppp/8/3p4/3N4/8/PP3PPP/5RK1 w - - 0 1",
                             "candidates": [], "player_elo": 1400, "language": "fr"},
     "claims": [
         ("Le pion noir en d5 contrôle c4 et e4.", "vrai"),
         ("Le cavalier blanc en d4 attaque d5.", "faux"),
     ]},
    {"id": "T6", "request": {"mode": "verified_only", "fen": "8/k1P5/2K5/8/8/8/8/8 w - - 0 1",
                             "candidates": ["c7c8q", "c7c8r"], "player_elo": 1200, "language": "fr"},
     "claims": [
         ("Après c8=R, le seul coup des Noirs est Ka6.", "vrai"),
         ("Après c8=R, la tour blanche en c8 contrôle b8 et a8.", "vrai"),
         ("Après c8=R, les Noirs doivent jouer Kb6.", "faux"),
         ("Après c8=R, la tour blanche en c8 contrôle a6.", "faux"),
     ]},
    {"id": "SARFA", "request": {"mode": "engine_enriched", "fen": "2q3k1/p4ppp/8/3N4/8/8/P4PPP/R5K1 w - - 0 1",
                                "candidates": ["d5e7", "a2a3"], "include_sarfa": True, "depth": 10,
                                "temperature_cp": 150, "use_cache": False, "language": "fr"},
     "claims": [
         ("Selon Stockfish, le meilleur coup est Ne7+.", "vrai"),
         ("Après Ne7+ Kf8 Nxc8, le cavalier capture la dame.", "vrai"),
         ("Selon Stockfish, le meilleur coup est a3.", "faux"),
     ]},
]
