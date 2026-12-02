import unittest
from unittest.mock import AsyncMock, patch

import chess

from backend.chess_analysis import position
from backend.coach_orchestrator import coach, summary
from backend.position_evidence import PositionEvidence
from backend.response_validator import SelectionRejected, validate_position_answer
from test_prototype import fixture


class GroundingTest(unittest.TestCase):
    def setUp(self):
        board = chess.Board()
        self.evidence = PositionEvidence()
        first = fixture(board, ["e2e4", "e7e5", "g1f3"], 35)
        second = fixture(board, ["d2d4", "d7d5"], 20)
        self.evidence.engine(board, first, None, summary(first))
        self.evidence.engine(board, second, [chess.Move.from_uci("d2d4")], summary(second))
        self.evidence.observations(["Le pion e2 est défendu par le roi e1."])

    def validate(self, text):
        return validate_position_answer({"answer": text}, self.evidence.rows, guided=False)

    def test_prose_survives_without_templates_or_internal_ids(self):
        text = ("On peut commencer par 1. e4 e5 [[e1]]. "
                "L’idée est d’ouvrir du jeu pour ses pièces. L’importance du centre dépend ensuite de ce que chaque camp peut y faire.")
        self.assertEqual(self.validate(text), text.replace(" [[e1]]", ""))

    def test_cannot_join_independent_variations_or_invent_turn(self):
        for text in (
            "La suite est 1. e4 d5 [[e1]][[e2]].",
            "La suite est 1… e4 e5 [[e1]].",
            "La suite est 9. e4 e5 [[e1]].",
            "Jouer h5 [[e1]].",
            "Après Cf5, tout est simple [[e1]].",
        ):
            with self.subTest(text=text), self.assertRaisesRegex(SelectionRejected, "position_move_or_line_unverified"):
                self.validate(text)

    def test_wrong_score_best_move_and_attack_are_rejected(self):
        for text, rule in (
            ("Stockfish évalue à +0,55 [[e1]].", "position_score_unverified"),
            ("Le meilleur coup est d4 [[e2]].", "position_best_move_unverified"),
            ("Le roi e1 attaque le pion e2 [[e3]].", "position_claim_mismatched_evidence"),
            ("Nf3 capture un pion [[e1]].", "position_tactical_claim_unverified"),
        ):
            with self.subTest(text=text), self.assertRaisesRegex(SelectionRejected, rule):
                self.validate(text)
        self.assertIn("+0,35", self.validate(self.evidence.rows["e1"]["score_statement"].rstrip(".") + " [[e1]]."))

    def test_no_solution_in_guided_answer(self):
        for text in ("Le meilleur coup est e4.", "Avance ton pion de deux cases.", "Joue d’abord Cf5.", "Stockfish donne +1,50."):
            with self.subTest(text=text), self.assertRaisesRegex(SelectionRejected, "guided_disclosure"):
                validate_position_answer({"answer": text}, {}, guided=True)


class DialogueTest(unittest.IsolatedAsyncioTestCase):
    async def test_position_followup_preserves_referent_and_level(self):
        board = position(chess.STARTING_FEN, ["e2e4", "e7e5", "g1f3"])
        old = "Pourquoi ce coup ?"
        history = [{"question": old, "answer": "Le cavalier vient de se développer."}]
        source = board.copy()
        source.pop()
        engine = AsyncMock()
        engine.analyse.return_value = fixture(source, ["g1f3", "b8c6"], 35)
        with patch("backend.coach_orchestrator.explain", return_value={
            "answer": "C’est simplement une pièce de plus qui participe au jeu."
        }) as model:
            answer = await coach(board, "Explique plus simplement.", "auto", "ollama", engine, history=history)
        self.assertEqual(answer["source"], "ollama")
        self.assertEqual(answer["text"], "C’est simplement une pièce de plus qui participe au jeu.")
        context = model.await_args.kwargs["analysis_context"]
        self.assertEqual(context["intent"], "previous")
        self.assertEqual(context["fen"], source.fen())
        self.assertEqual(context["displayed_fen"], board.fen())
        self.assertEqual(context["echanges_recents"], history)
        self.assertEqual(context["detail"], "simple")
        self.assertEqual(context["coups_demandes"][0]["san"], "Nf3")
        self.assertEqual(engine.analyse.await_count, 1)

    async def test_negation_overrides_direct_and_hides_evidence_from_model(self):
        board = chess.Board()
        engine = AsyncMock()
        engine.analyse.return_value = fixture(board, ["e2e4", "e7e5"], 45)
        with patch("backend.coach_orchestrator.explain", side_effect=[
            {"answer": "Joue e4."},
            {"answer": "Quelles réponses adverses limiteraient ton développement ?"},
        ]) as model:
            reply = await coach(board, "Explique le plan sans me donner le meilleur coup.", "direct",
                                "openrouter", engine, history=[{"question": "Le meilleur coup ?", "answer": "e4"}])
        self.assertEqual(reply["source"], "openrouter")
        self.assertNotIn("e4", reply["text"])
        self.assertEqual(model.await_count, 2)
        context = model.await_args.kwargs["analysis_context"]
        self.assertEqual(context["mode"], "guided")
        for forbidden in ("preuves", "coups_recents", "echanges_recents", "coups_demandes"):
            self.assertNotIn(forbidden, context)
        engine.analyse.assert_not_awaited()
