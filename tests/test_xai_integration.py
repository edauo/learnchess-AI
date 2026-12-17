"""Correctifs des validateurs et branchement XAI-Stockfish (XAI_CONTEXT=1)."""
import os
import unittest
from unittest.mock import AsyncMock, patch

import chess

from backend.coach_orchestrator import coach
from backend.factual_validation import validate_conversation
from backend.position_evidence import PositionEvidence
from backend.response_validator import SelectionRejected
from backend.stockfish_service import Stockfish
from backend.xai_context import verified_facts
from integration_xai.adapter import xai_dir

T3 = "q3k3/4n3/8/8/8/8/8/4R1K1 b - - 0 1"
T6 = "8/k1P5/2K5/8/8/8/8/8 w - - 0 1"
XAI = xai_dir() is not None


def accepted(text, board, evidence=None):
    try:
        validate_conversation(text, evidence or {}, board, guided=False, general=False)
        return True
    except SelectionRejected:
        return False


def line(fen, *sans):
    board, evidence, moves = chess.Board(fen), PositionEvidence(), []
    current = board.copy()
    for san in sans:
        moves.append(current.parse_san(san))
        current.push(moves[-1])
    evidence.line(board, moves, "candidate")
    return board, evidence.rows


class FeminineColourTest(unittest.TestCase):
    """« tour blanche » et « dame noire » étaient ignorées par le contrôle de géométrie."""

    def test_true_statement_is_accepted(self):
        self.assertTrue(accepted("La tour blanche en e1 attaque e7.", chess.Board(T3)))

    def test_false_statement_is_rejected(self):
        self.assertFalse(accepted("La tour blanche en e1 contrôle e8.", chess.Board(T3)))

    def test_wrong_colour_is_rejected(self):
        self.assertFalse(accepted("La tour noire en e1 attaque e7.", chess.Board(T3)))

    def test_masculine_still_works(self):
        self.assertFalse(accepted("Le roi blanc en e1 attaque e7.", chess.Board(T3)))


class ForcedReplyTest(unittest.TestCase):
    """« Après X, le seul coup est Y » : seul Y doit être unique, pas X."""

    def test_underpromotion_then_only_reply_is_accepted(self):
        board, rows = line(T6, "c8=R", "Ka6")
        self.assertTrue(accepted("Après c8=R, le seul coup des Noirs est Ka6.", board, rows))

    def test_wrong_only_reply_is_rejected(self):
        board, rows = line(T6, "c8=R", "Ka6")
        self.assertFalse(accepted("Après c8=R, le seul coup des Noirs est Kb6.", board, rows))

    def test_not_forced_is_rejected(self):
        board, rows = line(T6, "c8=B", "Kb8")
        self.assertFalse(accepted("Après c8=B, le seul coup des Noirs est Kb8.", board, rows))


class XaiSwitchTest(unittest.TestCase):
    def test_off_by_default(self):
        evidence = PositionEvidence()
        with patch.dict(os.environ, {"XAI_CONTEXT": "0"}):
            self.assertIsNone(verified_facts(chess.Board(T6), "?", [], evidence))
        self.assertEqual(evidence.rows, {})

    def test_failure_never_breaks_the_coach(self):
        evidence = PositionEvidence()
        with (patch.dict(os.environ, {"XAI_CONTEXT": "1"}),
              patch("integration_xai.adapter.load_xai", side_effect=ImportError("absent"))):
            self.assertIsNone(verified_facts(chess.Board(T6), "?", [], evidence))
        self.assertEqual(evidence.rows, {})

    @unittest.skipUnless(XAI, "XAI-Stockfish absent (XAI_STOCKFISH_DIR)")
    def test_on_adds_verified_lines_and_facts(self):
        evidence = PositionEvidence()
        board = chess.Board(T6)
        moves = [chess.Move.from_uci("c7c8r"), chess.Move.from_uci("c7c8q")]
        with patch.dict(os.environ, {"XAI_CONTEXT": "1"}):
            facts = verified_facts(board, "Quelle promotion ?", moves, evidence)
        self.assertTrue(facts)
        self.assertTrue(any("c8=R" in fact or "c7c8r" in fact for fact in facts))
        self.assertTrue(any(row.get("source") == "xai_stockfish" for row in evidence.rows.values()))


class CoachHookTest(unittest.IsolatedAsyncioTestCase):
    async def ask(self, value):
        board = chess.Board()
        board.push_san("e4")
        engine = Stockfish(None)
        engine.analyse = AsyncMock(side_effect=AssertionError("Stockfish must not run"))
        seen = {}

        def author(*args, analysis_context, **kwargs):
            seen.update(analysis_context)
            return {"answer": next(iter(analysis_context["preuves"].values()))["text"]}
        with patch.dict(os.environ, {"XAI_CONTEXT": value}), \
                patch("backend.coach_orchestrator.explain", side_effect=author):
            answer = await coach(board, "Qui a le trait ?", "direct", "ollama", engine)
        return answer, seen

    async def test_without_xai_context_is_unchanged(self):
        answer, seen = await self.ask("0")
        self.assertIn("Noirs", answer["text"])
        self.assertNotIn("faits_verifies_xai", seen)

    @unittest.skipUnless(XAI, "XAI-Stockfish absent (XAI_STOCKFISH_DIR)")
    async def test_with_xai_context_adds_verified_facts(self):
        answer, seen = await self.ask("1")
        self.assertIn("Noirs", answer["text"])
        self.assertTrue(seen.get("faits_verifies_xai"))
        self.assertTrue(any("Trait aux Noirs" in fact for fact in seen["faits_verifies_xai"]))


if __name__ == "__main__":
    unittest.main()
