"""Tests de synergie XAI-Stockfish -> validateurs de test/. Ignorés si le dépôt XAI est absent.

Depuis test/ :  python -m unittest integration_xai.test_xai_synergy -v
"""
import os
import unittest

import chess

from backend.factual_validation import validate_conversation
from backend.response_validator import SelectionRejected

try:
    from .adapter import load_xai, to_evidence
    ContextRequest, build_context, StockfishEngine, _ = load_xai()
except ImportError as error:  # dépôt XAI absent ou dépendances manquantes
    SKIP = str(error)
else:
    SKIP = None
from .scenarios import SCENARIOS


def accepted(text, board, evidence):
    try:
        validate_conversation(text, evidence, board, guided=False, general=False)
        return True
    except SelectionRejected:
        return False


@unittest.skipIf(SKIP, SKIP or "")
class XaiSynergy(unittest.TestCase):
    def context(self, request):
        return build_context(ContextRequest(**request)).model_dump(mode="json")

    def test_rules_only_scenarios_are_judged_correctly_with_xai_evidence(self):
        for scenario in SCENARIOS:
            if scenario["request"]["mode"] != "verified_only":
                continue
            board = chess.Board(scenario["request"]["fen"])
            evidence = to_evidence(self.context(scenario["request"]))
            for text, truth in scenario["claims"]:
                with self.subTest(scenario=scenario["id"], claim=text):
                    self.assertEqual(accepted(text, board, evidence), truth == "vrai")

    def test_xai_lines_replay_in_test_evidence(self):
        request = next(s["request"] for s in SCENARIOS if s["id"] == "T6")
        rows = to_evidence(self.context(request))
        lines = [[step["uci"] for step in row["line"]] for row in rows.values()]
        self.assertIn(["c7c8r", "a7a6"], lines)  # réponse unique prouvée par XAI
        self.assertIn(["c7c8q"], lines)          # pat : aucune réponse

    def test_false_claims_stay_rejected_with_xai_evidence(self):
        for scenario in SCENARIOS:
            if scenario["request"]["mode"] != "verified_only":
                continue
            board = chess.Board(scenario["request"]["fen"])
            evidence = to_evidence(self.context(scenario["request"]))
            for text, truth in scenario["claims"]:
                if truth == "faux":
                    with self.subTest(claim=text):
                        self.assertFalse(accepted(text, board, evidence))

    @unittest.skipUnless(os.getenv("STOCKFISH_PATH"), "STOCKFISH_PATH non défini")
    def test_engine_scores_reach_best_move_check(self):
        request = next(s["request"] for s in SCENARIOS if s["id"] == "SARFA")
        engine = StockfishEngine(path=os.environ["STOCKFISH_PATH"]).start()
        try:
            ctx = build_context(ContextRequest(**request), engine).model_dump(mode="json")
        finally:
            engine.close()
        board = chess.Board(request["fen"])
        evidence = to_evidence(ctx)
        self.assertTrue(accepted("Selon Stockfish, le meilleur coup est Ne7+.", board, evidence))
        self.assertFalse(accepted("Selon Stockfish, le meilleur coup est a3.", board, evidence))


if __name__ == "__main__":
    unittest.main()
