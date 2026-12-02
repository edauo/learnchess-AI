import unittest
from unittest.mock import AsyncMock, patch

import chess

from backend.coach_orchestrator import coach
from test_prototype import fixture

FEN = "r1bqkbnr/ppp2ppp/2n5/3p4/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 0 3"
QUESTIONS = (
    "Vois-tu une faille pour les Blancs ?",
    "Pourquoi le meilleur coup est-il a3 ?",
    "Que se passe-t-il si je joue h3 ?",
    "Quel plan conseillerais-tu aux Noirs ?",
    "Quelle est la meilleure séquence ?",
)


class TargetedCoachTest(unittest.IsolatedAsyncioTestCase):
    async def test_same_fen_five_different_questions(self):
        board = chess.Board(FEN)
        after_h3 = board.copy()
        after_h3.push_san("h3")
        best = fixture(board, ["e4d5", "d8d5"], 180)
        cases = [
            ([], ("pion e4 des Blancs", "sans défense directe", "d5")),
            ([best, fixture(board, ["a2a3", "d5e4"], -110)], ("exd5 en tête", "a3", "dxe4")),
            ([fixture(after_h3, ["d5e4", "f3h4"], -100)], ("Après 3. h3", "dxe4", "attaque aussi f3")),
            ([], ("Pour les Noirs", "pression sur le centre", "Les Blancs ont le trait")),
            ([best], ("Continuation de référence", "3. exd5 3… Qxd5")),
        ]
        answers = set()
        for index, (question, (lines, expected)) in enumerate(zip(QUESTIONS, cases)):
            with self.subTest(question=question):
                engine = AsyncMock()
                engine.analyse.side_effect = lines
                answer = await coach(board, question, "auto", "local", engine)
                for phrase in expected:
                    self.assertIn(phrase, answer["text"])
                self.assertEqual(engine.analyse.await_count, len(lines))
                if index != 4:
                    self.assertNotIn("Continuation de référence", answer["text"])
                if index == 1:
                    self.assertEqual(engine.analyse.await_args.args[1], [chess.Move.from_uci("a2a3")])
                if index == 2:
                    self.assertEqual(engine.analyse.await_args.args[0].fen(), after_h3.fen())
                answers.add(answer["text"])
        self.assertEqual(len(answers), 5)
        self.assertEqual(board.fen(), FEN)

    async def test_model_context_and_one_targeted_retry(self):
        board = chess.Board(FEN)
        engine = AsyncMock()
        engine.analyse.return_value = fixture(board, ["e4d5", "d8d5"], 180)
        for repaired, source in (({"answer": "Essayez 3. exd5 Qxd5 [[e1]]."}, "ollama"),
                                 ({"answer": "Essayez Qh7# [[e1]]."}, "repli local")):
            with patch("backend.coach_orchestrator.explain", side_effect=[
                {"answer": "Essayez Qh7# [[e1]]."}, repaired,
            ]) as provider:
                answer = await coach(board, QUESTIONS[-1], "direct", "ollama", engine)
            self.assertEqual(answer["source"], source)
            self.assertEqual(provider.await_count, 2)
            error = provider.await_args.kwargs["repair"]
            self.assertEqual(error.rule, "position_move_or_line_unverified")
            self.assertIn("Qh7#", error.fragment)
            self.assertEqual(provider.await_args.kwargs["analysis_context"]["fen"], FEN)
            self.assertEqual(provider.await_args.kwargs["analysis_context"]["intent"], "best")

    async def test_candidate_comparison_and_same_position_followup(self):
        board = chess.Board(FEN)
        engine = AsyncMock()
        engine.analyse.side_effect = [
            fixture(board, ["a2a3", "d5e4"], -200),
            fixture(board, ["h2h3", "d5e4"], -100),
        ]
        answer = await coach(board, "Compare a3 et h3", "direct", "local", engine)
        self.assertIn("Comparaison", answer["text"])
        self.assertEqual([call.args[1][0].uci() for call in engine.analyse.await_args_list], ["a2a3", "h2h3"])
        engine.reset_mock()
        answer = await coach(board, "Et pour les Noirs ?", "direct", "local", engine,
                             followup=QUESTIONS[0])
        self.assertIn("Noirs", answer["text"])
        engine.analyse.assert_not_awaited()
