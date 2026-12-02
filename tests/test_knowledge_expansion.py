import unittest
from unittest.mock import AsyncMock, patch

import chess

from backend.coach_orchestrator import coach
from rag.retriever import retrieve

FEN = "2b1k3/8/4p3/3pP3/3P4/5N2/1P1P4/2B1K3 w - - 0 1"
PASSIVE = "Mon fou est bloqué par mes pions."
COMPARE = "Pourquoi mon cavalier est-il meilleur que son fou ?"
QUESTIONS = (
    ("Mon fou ne sert à rien.", "piece_activity"),
    ("Pourquoi cette pièce est-elle passive ?", "piece_activity"),
    ("Comment améliorer mon fou ?", "piece_activity"),
    (PASSIVE, "piece_activity"),
    (COMPARE, "minor_piece_comparison"),
    ("Quand un mauvais fou peut-il être utile ?", "minor_piece_comparison"),
    ("Comment choisir des coups candidats ?", "candidate_calculation"),
    ("Comment attaquer une majorité avec une minorité ?", "majorities_minorities"),
    ("Qu’est-ce que la triangulation ?", "triangulation"),
)


class KnowledgeExpansionTest(unittest.IsolatedAsyncioTestCase):
    def test_retrieval_reference_set(self):
        for question, expected in QUESTIONS:
            with self.subTest(question=question):
                self.assertEqual(retrieve(question)[0]["id"], expected)
        self.assertEqual(retrieve("Quel temps fait-il ?"), [])
        self.assertIn("piece_activity", [row["id"] for row in retrieve(COMPARE)])
        self.assertIn("pawn_breaks", [row["id"] for row in retrieve(PASSIVE)])

    async def test_position_and_followup_preserve_verified_blockers(self):
        board = chess.Board(FEN)
        self.assertTrue(board.is_valid())
        engine = AsyncMock()
        first = await coach(board, PASSIVE, "auto", "local", engine)
        self.assertIn("b2, d2", first["text"])
        self.assertIn("aucun", first["text"])
        self.assertRegex(first["text"], r"poussée légale (?:b[34]|d3) libère")
        follow = await coach(board, "Comment ?", "auto", "local", engine,
                             history=[{"question": PASSIVE, "answer": first["text"]}])
        self.assertIn("b2, d2", follow["text"])
        self.assertEqual(follow["subject"], PASSIVE)
        moved = board.copy()
        moved.push_san("d3")
        second = await coach(moved, "Comment améliorer le fou blanc c1 ici ?", "auto", "local", engine)
        self.assertIn("pions amis en b2", second["text"])
        self.assertNotIn("b2, d2", second["text"])
        engine.analyse.assert_not_awaited()

    async def test_comparison_preserves_both_camps_and_uncertainty(self):
        board = chess.Board(FEN)
        engine = AsyncMock()
        answer = "Le cavalier a besoin d’une bonne case durable; le fou, d’une diagonale qui puisse s’ouvrir."
        with patch("backend.coach_orchestrator.explain", return_value={"answer": answer + " [[e1]]."}) as model:
            result = await coach(board, COMPARE, "auto", "ollama", engine)
        self.assertEqual(result["source"], "ollama")
        self.assertEqual(model.await_args.kwargs["analysis_context"]["fen"], FEN)
        self.assertIn(answer, result["text"])
        self.assertNotIn("[[", result["text"])
        evidence = str(model.await_args.kwargs["analysis_context"]["preuves"])
        self.assertIn("cavalier f3 (Blancs)", evidence)
        self.assertIn("fou c8 (Noirs)", evidence)
        engine.analyse.assert_not_awaited()

    async def test_theoretical_exception_comes_from_the_matching_card(self):
        result = await coach(chess.Board(), QUESTIONS[5][0], "auto", "local", AsyncMock())
        self.assertIn("mauvais fou", result["references"][0]["title"].lower())
        self.assertIn("peut protéger des pions", result["text"])
