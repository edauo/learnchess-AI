import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import chess

from backend.coach_orchestrator import coach
from backend.llm_service import LLMUnavailable
from rag.ingestion import build_index, chunks
from rag.retriever import retrieve
from test_prototype import fixture

QUESTIONS = (
    ("Qu’est-ce qu’une fourchette ?", "forks"),
    ("Comment exploiter un pion isolé ?", "isolated_pawns"),
    ("Pourquoi h3 est-il bon ici ?", "king_safety"),
    ("Explique la défense sicilienne", "sicilian_defense"),
    ("How do I play rook endgames?", "rook_endgames"),
    ("Que faire en zugzwang ?", "zugzwang"),
)


class RetrievalTest(unittest.TestCase):
    def test_reference_questions_and_index_persistence(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as directory:
            index = Path(directory) / "index.json"
            self.assertEqual(build_index(output=index), 59)
            for question, expected in QUESTIONS:
                with self.subTest(question=question):
                    self.assertIn(expected, [item["id"] for item in retrieve(question, index=index)])
            self.assertEqual(retrieve("Quel temps fait-il ?", index=index), [])
            with patch.dict(os.environ, {"RAG_ENABLED": "0"}):
                self.assertEqual(retrieve(QUESTIONS[0][0], index=index), [])
            index.unlink()
            self.assertEqual(retrieve(QUESTIONS[0][0], index=index), [])
            index.write_text("invalid JSON", encoding="utf-8")
            self.assertEqual(retrieve(QUESTIONS[0][0], index=index), [])

    def test_imported_positions_have_validated_san_and_attribution(self):
        indexed = {row["id"]: row for row in chunks()}
        self.assertIn("Be6+ Kd8 Qf8#", indexed["00sHx"]["text"])
        self.assertEqual(indexed["00sHx"]["references"][0]["license"], "CC0-1.0")
        self.assertEqual(chess.Board(indexed["00sHx"]["fen"]).turn, chess.WHITE)
        self.assertIn("+311", indexed["lichess_eval_sample"]["text"])

    def test_dense_index_and_lexical_recovery(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as directory:
            index = Path(directory) / "index.json"
            with patch("rag.ingestion.embed", side_effect=lambda texts, **kw: [
                [1, 0] if text.startswith("Fourchette\n") else [0, 1] for text in texts
            ]):
                build_index(output=index, model="fixture")
            with patch("rag.retriever.embed", return_value=[[1, 0]]):
                self.assertEqual(retrieve("gabel", index=index)[0]["id"], "forks")
            with patch("rag.retriever.embed", side_effect=ValueError("indisponible")):
                self.assertEqual(retrieve(QUESTIONS[0][0], index=index)[0]["id"], "forks")


class CoachRagTest(unittest.IsolatedAsyncioTestCase):
    async def test_sicilian_question_returns_document_in_local_mode_and_on_provider_error(self):
        question = "Explain the main ideas of the Sicilian Defense"
        engine = AsyncMock()
        for provider in ("local", "ollama", "openrouter"):
            with self.subTest(provider=provider), patch(
                    "backend.coach_orchestrator.discuss", side_effect=LLMUnavailable("unavailable")) as discuss:
                answer = await coach(chess.Board(), question, "auto", provider, engine)
                self.assertEqual(answer["source"], "local" if provider == "local" else "repli local")
                self.assertEqual(discuss.await_count, int(provider != "local"))
                self.assertIn("1. e4 c5", answer["text"])
                self.assertIn("contre-jeu", answer["text"])
                self.assertEqual(answer["references"][0]["title"], "Défense sicilienne")
        engine.analyse.assert_not_awaited()

    async def test_invalid_numbered_opening_example_uses_document(self):
        with patch("backend.llm_service.complete", return_value={
                "kind": "general", "answer": "Exemple : 1. e4 c5, 2. c5 d6, 3. d4 cxd4."}):
            result = await coach(chess.Board(), "Explique la défense sicilienne", "direct", "ollama", AsyncMock())
        self.assertEqual(result["source"], "repli local")
        self.assertIn("1. e4 c5", result["text"])
        self.assertNotIn("2. c5", result["text"])

    async def test_general_prompt_with_and_without_documents(self):
        query = QUESTIONS[1][0]
        board = chess.Board()
        engine = AsyncMock()
        response = {"kind": "general", "answer": "Bloquez le pion et augmentez la pression."}
        for enabled, count in (("1", 4), ("0", 3)):
            with patch.dict(os.environ, {"RAG_ENABLED": enabled}):
                with patch("backend.llm_service.complete", return_value=response) as complete:
                    answer = await coach(board, query, "direct", "ollama", engine)
            self.assertEqual(answer["text"], response["answer"])
            messages = complete.await_args.args[1]
            self.assertEqual(len(messages), count)
            self.assertEqual("references" in answer, enabled == "1")
            if enabled == "1":
                payload = json.loads(messages[-1]["content"])
                self.assertEqual(payload["references_documentaires"][0]["id"], "isolated_pawns")
        engine.analyse.assert_not_awaited()

    async def test_engine_retains_ownership_of_position_claims(self):
        board = chess.Board()
        engine = AsyncMock()
        engine.analyse.side_effect = [
            fixture(board, ["e2e4", "e7e5"], 30), fixture(board, ["h2h3", "d7d5"], 0),
        ]
        with patch("backend.llm_service.complete", return_value={"answer": "Je comparerais h3 [[e2]]. Le principe visé est de limiter les cases utiles."}) as complete:
            result = await coach(board, QUESTIONS[2][0], "direct", "openrouter", engine)
        self.assertEqual(engine.analyse.await_count, 2)
        self.assertIn("h3", result["text"])
        messages = complete.await_args.args[1]
        context = json.loads(messages[-1]["content"])
        self.assertIn("references_documentaires", context)
        self.assertEqual(context["fen"], board.fen())
        self.assertEqual(context["preuves"]["e2"]["roots"], ["h2h3"])
        self.assertTrue(result["references"])

    async def test_piece_attack_uses_board_without_retrieval(self):
        board = chess.Board("4k3/8/8/3p4/4N3/8/8/4K3 w - - 0 1")
        engine = AsyncMock()
        with (patch("backend.coach_orchestrator.references", side_effect=AssertionError("RAG not required")),
              patch("backend.coach_orchestrator.explain", return_value={
                  "answer": "Le cavalier en e4 est bien attaqué par le pion noir."
              }) as author):
            result = await coach(board, "Mon cavalier est-il attaqué ?", "direct", "ollama", engine)
        self.assertIn("cavalier en e4", result["text"])
        self.assertEqual(result["source"], "ollama")
        self.assertEqual(author.await_args.kwargs["analysis_context"]["fen"], board.fen())
        engine.analyse.assert_not_awaited()
