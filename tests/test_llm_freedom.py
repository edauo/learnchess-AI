import json
import unittest
from unittest.mock import AsyncMock, patch

import chess
import httpx
from fastapi.testclient import TestClient

from backend.coach_agent import CoachAgent
from backend.coach_orchestrator import coach, summary
from backend.llm_service import COACH_SYSTEM, discuss, explain
from backend.main import create_app
from backend.position_evidence import PositionEvidence
from backend.response_validator import SelectionRejected, validate_discussion, validate_position_answer
from backend.stockfish_service import Stockfish
from test_prototype import fixture


class FreedomValidationTest(unittest.TestCase):
    def setUp(self):
        self.board = chess.Board()
        self.proofs = PositionEvidence()
        result = fixture(self.board, ["e2e4", "d7d5", "e4d5", "d8d5"], 35)
        self.proofs.engine(self.board, result, None, summary(result))

    def validate(self, text):
        return validate_position_answer(text, self.proofs.rows, guided=False)

    def test_free_structure_whitespace_and_length(self):
        text = "  Une idée possible\n\n" + ("L’activité se juge selon les tâches des pièces.\n" * 140) + "\n"
        self.assertGreater(len(text), 4200)
        self.assertEqual(self.validate(text), text)
        self.assertEqual(validate_discussion(text), ("general", text))
        self.assertEqual(self.validate("Je ne peux pas conclure avec ces seules données."), "Je ne peux pas conclure avec ces seules données.")

    def test_scores_and_captures_can_be_paraphrased_without_citations(self):
        for text in (
            "Stockfish donne +0.35 aux Blancs à profondeur 14.",
            "Le score, côté blanc, vaut +0,35 dans cette recherche.",
            "Avec exd5, les Blancs prennent le pion en d5 et ouvrent du jeu.",
            "Les Blancs capturent le pion en d5 dans cette suite.",
            "Une possibilité serait 1. Nf3, pour développer une pièce.",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.validate(text), text)

    def test_invented_analysis_illegal_moves_and_wrong_targets_still_fail(self):
        for text in (
            "Stockfish donne +3,50.",
            "Stockfish propose 1. e4 e5.",
            "La suite est 1. e4 e5 2. Qh5 Qxh5.",
            "Nf3 capture la dame.",
            "exd5 prend une tour en d5.",
        ):
            with self.subTest(text=text), self.assertRaises(SelectionRejected):
                self.validate(text)

    def test_computed_difference_is_supported_by_common_search_depth(self):
        other = fixture(self.board, ["d2d4", "d7d5"], -126)
        self.proofs.engine(self.board, other, [self.board.parse_san("d4")], summary(other))
        text = "L’écart entre les deux évaluations est de 1,61 pion."
        self.assertEqual(self.validate(text), text)
        with self.assertRaises(SelectionRejected):
            self.validate("La différence calculée est de 9,99 pions.")

    def test_chess_history_does_not_need_position_evidence(self):
        text = "Voici pourquoi les grands maîtres emploient parfois cette idée.\n\nLe choix dépend du style."
        self.assertEqual(validate_discussion(text), ("general", text))

    def test_true_geometric_relation_can_use_natural_wording(self):
        developed = self.board.copy()
        developed.push_san("Nf3")
        self.proofs.add("observation", text="", fen=developed.fen())
        text = "Le cavalier f3 contrôle e5, ce qui peut aider à disputer le centre."
        self.assertEqual(self.validate(text), text)
        with self.assertRaises(SelectionRejected):
            self.validate("Le cavalier f3 contrôle e8.")


class FreedomTransportTest(unittest.IsolatedAsyncioTestCase):
    async def test_providers_share_minimal_prompt_and_plain_text_contract(self):
        raw = "Je nuancerais cette idée.\n\nOn peut aussi préférer une position ouverte."
        payloads = []
        original = httpx.AsyncClient

        def client(**options):
            def respond(request):
                payloads.append(json.loads(request.content))
                if request.url.path.endswith("/api/chat"):
                    return httpx.Response(200, json={"model": "configured-local",
                                                     "message": {"content": raw}, "done_reason": "stop"})
                return httpx.Response(200, json={"model": "configured-remote", "choices": [
                    {"message": {"content": raw}, "finish_reason": "stop"}]})
            return original(transport=httpx.MockTransport(respond), **options)

        with (patch.dict("os.environ", {"OPENROUTER_API_KEY": "test-secret",
                                       "COACH_MAX_TOKENS": "2048", "COACH_TEMPERATURE": "0.3"}),
              patch("backend.llm_service.httpx.AsyncClient", side_effect=client)):
            for provider in ("ollama", "openrouter"):
                result = await discuss(provider, "Faut-il toujours fermer le centre ?", "", guided=False)
                self.assertEqual(result["answer"], raw)
                self.assertEqual(validate_discussion(result)[1], raw)
        self.assertEqual(payloads[0]["messages"], payloads[1]["messages"])
        self.assertEqual(payloads[0]["messages"][0]["content"], COACH_SYSTEM)
        self.assertNotIn("format", payloads[0])
        self.assertNotIn("response_format", payloads[1])
        self.assertEqual(payloads[0]["options"]["num_predict"], payloads[1]["max_tokens"])
        self.assertEqual(payloads[0]["options"]["temperature"], payloads[1]["temperature"])

    async def test_agent_accepts_plain_final_and_acknowledges_missing_data(self):
        agent = CoachAgent()
        agent.capabilities.native = AsyncMock(return_value=False)
        board = chess.Board()
        answer = "Je ne dispose pas encore d’une analyse pour départager ces idées. Quel aspect voulez-vous explorer ?"
        with patch("backend.coach_agent.complete", return_value=answer):
            result = await coach(board, "Quel est le plan ?", "auto", "ollama", AsyncMock(), agent=agent)
        self.assertEqual(result, {"source": "ollama", "text": answer})

    async def test_positional_response_does_not_require_json(self):
        text = "On peut commencer par le développement.\n\nJe garderais le choix du plan ouvert."
        with patch("backend.llm_service.complete", return_value=text) as model:
            result = await explain("ollama", "Quel plan ?", analysis_context={"mode": "direct"})
        self.assertEqual(result, text)
        self.assertIsNone(model.await_args.args[2])


class FreedomApiTest(unittest.TestCase):
    def test_history_keeps_full_answer_and_more_than_three_turns(self):
        engine = Stockfish(None)
        history = [{"question": "Précise un point.", "answer": "Conseil utile. " * 400} for _ in range(5)]
        with (patch("backend.coach_orchestrator.discuss", return_value="Un plan dépend des objectifs.") as model,
              TestClient(create_app(engine)) as client):
            response = client.post("/api/coach", json={
                "provider": "ollama", "question": "Pourquoi les maîtres étudient les finales ?", "history": history,
            })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["provider_used"], "ollama")
        self.assertEqual(model.await_args.kwargs["history"], history)

