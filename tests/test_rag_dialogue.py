import json
import unittest
from unittest.mock import AsyncMock, patch

import chess

from backend.coach_orchestrator import coach
from rag.retriever import retrieve


QUESTIONS = (
    "Comment contrôler le centre ?", "Comment ?", "Donne-moi un exemple.",
    "Pourquoi est-ce important ?", "Comment dominer les cases centrales ?",
    "Qu'est-ce qu'un clouage ?", "Comment exploiter un clouage ?",
    "Et dans ma position actuelle ?",
)
PIN_BOARD = "4k3/4n3/8/8/8/8/8/K3R3 w - - 0 1"


class RagDialogueTest(unittest.IsolatedAsyncioTestCase):
    async def test_local_conversation_with_board_followup(self):
        history = []
        answers = []
        engine = AsyncMock()
        for question in QUESTIONS:
            result = await coach(chess.Board(PIN_BOARD), question, "auto", "local", engine, history=history)
            answers.append(result["text"])
            history = [*history, {"question": question, "answer": result["text"]}][-3:]
        for index, phrase in enumerate(("f3", "f3", "1. e4 e5 2. Nf3", "donne plus de choix",
                                         "case centrale", "clouage", "second attaquant", "e7 (Noirs)")):
            self.assertIn(phrase, answers[index])
        self.assertEqual(len(set(answers[1:4])), 3)
        engine.analyse.assert_not_awaited()

    async def test_each_provider_gets_history_and_document_and_returns_its_prose(self):
        for provider in ("ollama", "openrouter"):
            history = []
            with patch("backend.llm_service.complete") as completion:
                for index, question in enumerate(QUESTIONS):
                    generated = (
                        "Une poussée soutenue peut ouvrir le jeu.",
                        "Développez d’abord une pièce mineure.",
                        "Un cavalier en f3 surveille d4.",
                        "Cela donne aux pièces davantage de mobilité.",
                        "La lutte concerne quatre cases.",
                        "Une pièce fait écran devant une cible.",
                        "Augmentez la pression sur la pièce immobilisée.",
                        "Le cavalier noir en e7 est cloué au roi dans la position affichée.",
                    )[index]
                    completion.return_value = {"kind": "general", "answer": generated}
                    result = await coach(chess.Board(PIN_BOARD), question, "auto", provider, AsyncMock(),
                                         history=history)
                    if index <= 7:
                        self.assertEqual(result["source"], provider)
                        self.assertEqual(result["text"], generated)
                        messages = [json.loads(msg["content"]) for msg in completion.await_args.args[1] if msg["role"] == "user"]
                        if index < 7:
                            document = next(msg for msg in messages if "references_documentaires" in msg)
                            self.assertEqual(document["references_documentaires"][0]["id"],
                                             "center_control" if index < 5 else "pins")
                        if index in (1, 2, 3):
                            self.assertIn({"echanges_recents": history, "demande_a_traiter": question}, messages)
                    else:
                        self.assertEqual(result["source"], "local")
                        self.assertIn("e7 (Noirs)", result["text"])
                    history = [*history, {"question": question, "answer": result["text"]}][-3:]
                self.assertEqual(completion.await_count, 8)

    async def test_repeated_model_answer_is_not_rejected_for_similarity(self):
        previous = "Le centre donne plus de choix aux pièces."
        history = [{"question": QUESTIONS[0], "answer": previous}]
        with patch("backend.llm_service.complete", return_value={"kind": "general", "answer": previous}):
            result = await coach(chess.Board(), "Comment ?", "auto", "ollama", AsyncMock(), history=history)
        self.assertEqual(result["source"], "ollama")
        self.assertEqual(result["text"], previous)

    async def test_center_paraphrases_share_retrieval_and_avoid_engine(self):
        for question in (QUESTIONS[0], QUESTIONS[4], "Comment prendre le contrôle de d4 et e4 ?"):
            self.assertEqual(retrieve(question)[0]["id"], "center_control")
            engine = AsyncMock()
            answer = await coach(chess.Board(), question, "auto", "local", engine)
            self.assertIn("case centrale", answer["text"])
            engine.analyse.assert_not_awaited()
