import unittest
from unittest.mock import AsyncMock, patch

import chess

from backend.coach_orchestrator import coach
from backend.llm_service import LLMUnavailable
from backend.stockfish_service import Stockfish
from test_prototype import MATE_IN_ONE, fixture


class ConversationTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.board = chess.Board()
        self.engine = Stockfish(None)
        self.engine.analyse = AsyncMock(side_effect=AssertionError("Stockfish must not run"))

    async def ask(self, question, provider="ollama", **kwargs):
        return await coach(self.board, question, "direct", provider, self.engine, **kwargs)

    async def test_general_question_and_followup_use_provider_without_board(self):
        response = {"kind": "general", "answer": "The Sicilian challenges White’s control of the centre asymmetrically."}
        question = "What are the ideas behind 1. e4 c5 in the Sicilian?"
        with patch.dict("os.environ", {"RAG_ENABLED": "0"}), patch(
                "backend.coach_orchestrator.discuss", new_callable=AsyncMock, return_value=response) as discuss:
            answer = await self.ask(question, "openrouter")
            self.assertEqual(answer, {"text": response["answer"], "source": "openrouter"})
            await self.ask("Could you give an example?", "openrouter", followup=question)
        discuss.assert_awaited_with("openrouter", "Could you give an example?", question, guided=False)
        self.engine.analyse.assert_not_awaited()

    async def test_general_fallback_without_engine(self):
        with patch("backend.coach_orchestrator.discuss", side_effect=LLMUnavailable("unavailable")) as discuss:
            answer = await self.ask("Comment fonctionne le roque ?")
            discuss.assert_awaited_once()
            self.assertEqual(answer["source"], "repli local")
            self.assertIn("deux cases", answer["text"])
            self.assertIn("1. e4 c5", (await self.ask("What is the Sicilian Defense in chess?"))["text"])
            answer = await self.ask("How should I study chess openings?")
            self.assertEqual(answer["source"], "repli local")
        self.engine.analyse.assert_not_awaited()

    async def test_domain_and_ungrounded_position_claim(self):
        with patch("backend.coach_orchestrator.discuss", return_value={"kind": "outside", "answer": ""}):
            answer = await self.ask("Tell me how to bake bread.")
        self.assertEqual(answer["source"], "local")
        with patch("backend.coach_orchestrator.discuss", return_value={
            "kind": "general", "answer": "Dans cette position, Stockfish confirme que les Blancs gagnent.",
        }):
            answer = await self.ask("Comment apprendre à repérer les fourchettes ?")
        self.assertEqual(answer["source"], "repli local")
        self.assertNotIn("gagnent", answer["text"])
        self.engine.analyse.assert_not_awaited()

    async def test_position_facts_use_actual_board_without_engine(self):
        self.board.push_san("e4")
        def author(*args, analysis_context, **kwargs):
            return {"answer": next(iter(analysis_context["preuves"].values()))["text"]}
        with patch("backend.coach_orchestrator.explain", side_effect=author) as model:
            self.assertIn("Noirs", (await self.ask("Qui a le trait ?"))["text"])
            self.assertIn("pion", (await self.ask("Quelle pièce est en e4 ?"))["text"])
            self.assertIn("légal", (await self.ask("Puis-je jouer e5 ?"))["text"])
            self.assertIn("illégal", (await self.ask("Puis-je jouer e4 ?"))["text"])
            self.board = chess.Board(MATE_IN_ONE)
            self.assertIn("Qg7#", (await self.ask("Y a-t-il un mat en un ?"))["text"])
        self.assertEqual(self.board.fen(), MATE_IN_ONE)
        self.engine.analyse.assert_not_awaited()

    async def test_fen_in_question_is_not_mistaken_for_displayed_position(self):
        with patch("backend.coach_orchestrator.discuss", side_effect=AssertionError("no LLM")):
            result = await self.ask(f"Evaluate this position: {MATE_IN_ONE}")
        self.assertIn("Chargez le FEN", result["text"])
        self.engine.analyse.assert_not_awaited()

    async def test_evaluation_answers_without_automatic_variation(self):
        self.engine.analyse = AsyncMock(return_value=fixture(self.board, ["e2e4", "e7e5"], 35))
        answer = await self.ask("Évalue cette position", "local")
        self.engine.analyse.assert_awaited_once_with(self.board)
        self.assertIn("+0,35", answer["text"])
        self.assertNotIn("e4", answer["text"])
