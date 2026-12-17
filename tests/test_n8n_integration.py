import json
import unittest
from pathlib import Path
from unittest.mock import patch

import chess

from backend.n8n_client import N8nUnavailable, dispatch
from backend.position_context import build_context


class PositionContextTests(unittest.TestCase):
    def test_facts_are_derived_from_current_board(self):
        board = chess.Board("4k3/8/8/8/8/8/4R3/4K3 w - - 0 1")
        context = build_context(board, "What is attacked?")
        self.assertEqual(context["facts"]["fen"], board.fen())
        self.assertIn("e8", [row["square"] for row in context["facts"]["attacked_pieces"]])
        self.assertEqual(context["facts"]["previous_fen"], None)

    def test_last_move_facts_use_previous_position(self):
        previous = chess.Board()
        move = previous.parse_uci("e2e4")
        board = previous.copy()
        board.push(move)
        facts = build_context(board, "Why this move?", previous, move.uci())["facts"]
        self.assertEqual(facts["last_move"], "e2e4")
        self.assertTrue(facts["last_move_facts"])
        self.assertEqual(facts["previous_fen"], chess.Board().fen())


class N8nAdapterTests(unittest.IsolatedAsyncioTestCase):
    async def test_rejects_missing_configuration(self):
        with patch.dict("os.environ", {"N8N_BASE_URL": ""}):
            with self.assertRaises(N8nUnavailable):
                await dispatch("facts", {})

    def test_workflow_exports_are_valid_and_inactive(self):
        root = Path(__file__).resolve().parents[1] / "n8n"
        for path in root.glob("workflow-*.json"):
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertFalse(data["active"])
            self.assertTrue(data["nodes"])


if __name__ == "__main__":
    unittest.main()
