"""Faux positifs des validateurs, relevés sur de vraies réponses du LLM (17/12/2026).

Chaque réponse enregistrée est rejouée dans validate_position_answer avec les preuves
qu'avait reçues le modèle. Une réponse juste doit passer, une réponse fausse doit rester
bloquée. Aucun appel au LLM ni à Stockfish.
"""
import json
import unittest
from pathlib import Path

import chess

from backend.position_evidence import PositionEvidence
from backend.response_validator import SelectionRejected, validate_position_answer

DATA = json.loads((Path(__file__).parent / "fixtures" / "llm_reponses_2026-12-17.json").read_text(encoding="utf-8"))


def verdict(answer, rows, fen):
    try:
        validate_position_answer({"answer": answer}, rows, guided=False, position_fen=fen)
        return "accept", None
    except SelectionRejected as error:
        return "reject", error.rule


class RecordedAnswersTest(unittest.TestCase):
    def test_recorded_answers(self):
        for case in DATA["cases"]:
            if case["expect"] == "either":
                continue
            with self.subTest(case=case["id"]):
                result, rule = verdict(case["answer"], case["rows"], case["position_fen"])
                self.assertEqual(result, case["expect"], rule)


def engine_rows(fen, *lines):
    board, evidence = chess.Board(fen), PositionEvidence()
    for sans, score in lines:
        moves, current = [], board.copy()
        for san in sans.split():
            moves.append(current.parse_san(san))
            current.push(moves[-1])
        evidence.line(board, moves, "engine", scope="candidates", depth=17, rank=1, hypothesis=None,
                            score_white=score)
    return evidence.rows


T3 = "q3k3/4n3/8/8/8/8/8/4R1K1 b - - 0 1"
T4 = "r5k1/5ppp/8/8/8/8/4R3/4R1K1 w - - 0 1"
T6 = "8/k1P5/2K5/8/8/8/8/8 w - - 0 1"
MATE2 = {"cp": None, "mate": 2, "winner": "Blancs"}
DRAW = {"cp": 0, "mate": None, "winner": None}


class FalsePositiveRulesTest(unittest.TestCase):
    def check(self, answer, rows, fen):
        return verdict(answer, rows, fen)[0]

    def test_true_illegality_is_accepted_and_false_one_rejected(self):
        self.assertEqual(self.check("Non, **Nc6 est illégal** dans cette position.", {}, T3), "accept")
        self.assertEqual(self.check("Non, Kd7 est illégal dans cette position.", {}, T3), "reject")

    def test_forced_mate_needs_an_engine_mate(self):
        rows = engine_rows(T4, ("Re8+ Rxe8 Rxe8#", MATE2))
        self.assertEqual(self.check("Re8+ force un mat en 2 coups.", rows, T4), "accept")
        self.assertEqual(self.check("Re8+ force un mat en 3 coups.", rows, T4), "reject")

    def test_only_winning_move_is_not_an_only_legal_move_claim(self):
        rows = engine_rows(T6, ("c8=R Ka6 Ra8#", MATE2), ("c8=Q", DRAW))
        self.assertEqual(self.check("c8=R est le seul coup gagnant (mat en 2).", rows, T6), "accept")

    def test_aside_names_the_forced_reply(self):
        rows = engine_rows(T6, ("c8=R Ka6 Ra8#", MATE2), ("c8=Q", DRAW))
        self.assertEqual(self.check("Ligne principale : 1. c8=R Ka6 (seul coup légal) 2. Ra8#.", rows, T6), "accept")
        rows = engine_rows("2q3k1/p4ppp/8/3N4/8/8/P4PPP/R5K1 w - - 0 1",
                           ("Ne7+ Kf8 Nxc8", {"cp": 878, "mate": None, "winner": None}))
        self.assertEqual(self.check("Après 1. Ne7+, 1… Kf8 (seul coup légal) puis 2. Nxc8.", rows,
                                    "2q3k1/p4ppp/8/3N4/8/8/P4PPP/R5K1 w - - 0 1"), "reject")

    def test_typographic_minus_keeps_the_sign(self):
        rows = engine_rows(T4, ("Re8+ Rxe8 Rxe8#", MATE2), ("Kf1", {"cp": -511, "mate": None, "winner": None}))
        self.assertEqual(self.check("Après Kf1, évaluation –5,11 : avantage décisif pour les Noirs.", rows, T4), "accept")
        self.assertEqual(self.check("Après Kf1, évaluation –5,11 : avantage décisif pour les Blancs.", rows, T4), "reject")

    def test_best_of_compared_candidates(self):
        rows = engine_rows(T6, ("c8=R Ka6 Ra8#", MATE2), ("c8=Q", DRAW))
        self.assertEqual(self.check("Meilleur coup : 1. c8=R.", rows, T6), "accept")
        self.assertEqual(self.check("Meilleur coup : 1. c8=Q.", rows, T6), "reject")


if __name__ == "__main__":
    unittest.main()
