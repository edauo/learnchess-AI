import json
import unittest
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import chess
import httpx
from fastapi.testclient import TestClient

from backend.main import create_app
from backend import main, llm_service
from backend.game_store import GameStore
from backend.performance import PerformanceJobs
from backend.response_validator import SelectionRejected, validate_position_answer
from backend.stockfish_service import Stockfish, engine_path
from test_prototype import fixture


class DiagnosticsTest(unittest.TestCase):
    def setUp(self):
        board = chess.Board()
        engine = Stockfish(None)

        async def analyse(*args, **kwargs):
            return fixture(board, ["e2e4", "e7e5"], 35)

        engine.analyse = analyse
        self.client = self.enterContext(TestClient(create_app(engine, agent_enabled=False)))

    def request(self, provider, handler, *, key="", question="Quelle est la meilleure séquence ?"):
        client_type = httpx.AsyncClient
        calls = []

        def mock_client(**options):
            def record(request):
                calls.append(request)
                return handler(request)

            return client_type(transport=httpx.MockTransport(record), **options)

        with patch.dict("os.environ", {"OPENROUTER_API_KEY": key,
                                       "OPENROUTER_MODEL": "nvidia/nemotron-3.5-lightning:free"}):
            with patch("backend.llm_service.httpx.AsyncClient", side_effect=mock_client):
                with self.assertLogs("uvicorn.error.coach", level="INFO") as logs:
                    result = self.client.post("/api/coach", json={"provider": provider, "question": question})
        events = [json.loads(record.getMessage()) for record in logs.records]
        ids = {event["request_id"] for event in events}
        self.assertEqual(len(ids), 1)
        self.assertNotIn(None, ids)
        self.assertEqual(result.status_code, 200)
        self.assertNotIn("diagnostic-secret-sentinel", "\n".join(logs.output))
        return result.json(), {entry["event"]: entry for entry in events}, calls

    def test_local_and_missing_key_do_not_call_transport(self):
        for provider, source, reason in [
            ("local", "local", "local_requested"),
            ("openrouter", "erreur fournisseur", "openrouter_key_missing"),
        ]:
            result, events, calls = self.request(provider, lambda _: self.fail("unexpected HTTP call"))
            self.assertEqual(result["source"], source)
            self.assertEqual(calls, [])
            selection = events["coach.generation"]
            self.assertEqual(selection.get("fallback_reason", selection.get("reason")), reason)
            self.assertEqual(selection["validation"], "not_run")

    def test_openrouter_http_and_validation_failures_are_distinct(self):
        for response, reason, rule in [
            (httpx.Response(401), "http_401", None),
            (httpx.Response(402), "http_402", None),
            (httpx.Response(429, json={"error": "diagnostic-secret-sentinel"}), "http_429", None),
            (httpx.Response(200, json={"choices": [{"message": {"content": ""}, "finish_reason": "length"}]}),
             "model_content_empty_or_wrong_type", None),
            (httpx.Response(200, json={"choices": [{"message": {"content": '{"answer":false}'}}]}), "position_answer_length", "position_answer_length"),
            (httpx.Response(200, json={"choices": [{"message": {"content": '{"answer":"Qh7# [[e1]]."}'}}]}),
             "position_move_or_line_unverified", "position_move_or_line_unverified"),
        ]:
            with self.subTest(reason=reason, rule=rule):
                result, events, calls = self.request("openrouter", lambda _: response, key="diagnostic-secret-sentinel")
                self.assertEqual(result["source"], "erreur fournisseur")
                self.assertEqual(result["error_code"], rule or reason)
                self.assertIsNone(result["provider_used"])
                self.assertEqual(len(calls), 2 if rule else 1)
                self.assertEqual(calls[0].url.host, "openrouter.ai")
                self.assertTrue(events["llm.call"]["response_received"])
                self.assertEqual(events["coach.generation"]["fallback_reason"], reason)
                self.assertEqual(events["coach.generation"].get("rule"), rule)

    def test_ollama_connection_failure_and_success(self):
        def disconnect(request):
            raise httpx.ConnectError("diagnostic-secret-sentinel", request=request)

        result, events, calls = self.request("ollama", disconnect)
        self.assertEqual(result["source"], "erreur fournisseur")
        self.assertEqual(result["error_code"], "ConnectError")
        self.assertEqual(result["error_category"], "network")
        self.assertIn("Impossible de joindre Ollama", result["text"])
        self.assertNotIn("Continuation de référence", result["text"])
        self.assertEqual(len(calls), 1)
        self.assertEqual(events["llm.call"]["reason"], "ConnectError")
        self.assertFalse(events["llm.call"]["response_received"])
        self.assertEqual(events["llm.call"]["error_category"], "network")
        self.assertFalse(events["llm.attempt"]["trust_env"])
        result, events, calls = self.request("ollama", lambda _: httpx.Response(200, json={
            "model": "qwen3:0.6b", "message": {"content": '{"answer":"Une ligne possible est 1. e4 e5 [[e1]]."}'}, "done_reason": "stop",
        }))
        self.assertEqual(result["source"], "ollama")
        self.assertEqual(result["provider_used"], "ollama")
        self.assertEqual(result["model"], "qwen3:0.6b")
        self.assertEqual(calls[0].url.path, "/api/chat")
        self.assertEqual(events["coach.generation"]["validation"], "accepted")

    def test_ollama_model_absent_and_timeout(self):
        result, _, _ = self.request("ollama", lambda _: httpx.Response(
            404, json={"error": "model 'diagnostic-secret-sentinel' not found"}))
        self.assertEqual(result["error_code"], "ollama_model_missing")
        self.assertEqual(result["error_category"], "http")
        self.assertIn("ollama list", result["text"])
        self.assertNotIn("diagnostic-secret-sentinel", result["text"])

        def timeout(request):
            raise httpx.ReadTimeout("diagnostic-secret-sentinel", request=request)

        result, _, calls = self.request("ollama", timeout)
        self.assertEqual(result["error_code"], "ReadTimeout")
        self.assertEqual(result["error_category"], "timeout")
        self.assertEqual(len(calls), 1)
        self.assertIn("réessayer", result["text"])
        retried, _, calls = self.request("ollama", lambda _: httpx.Response(200, json={
            "model": "qwen3:0.6b", "message": {"content": '{"answer":"Une ligne possible est 1. e4 e5 [[e1]]."}'},
        }))
        self.assertEqual(retried["status"], "ok")
        self.assertEqual(retried["provider_used"], "ollama")
        self.assertEqual(len(calls), 1)
        result, _, calls = self.request("local", lambda _: self.fail("unexpected HTTP call"))
        self.assertEqual(result["provider_used"], "local")
        self.assertIn("Continuation de référence", result["text"])
        self.assertEqual(calls, [])

    def test_ollama_validation_rejection_is_not_a_connection_error(self):
        result, events, calls = self.request("ollama", lambda _: httpx.Response(200, json={
            "model": "qwen2.5:3b", "message": {"content": '{"answer":false}'}, "done_reason": "stop",
        }))
        self.assertEqual(len(calls), 2)
        self.assertEqual(events["llm.call"]["outcome"], "success")
        self.assertEqual(events["llm.call"]["http_status"], 200)
        self.assertEqual(events["coach.generation"]["validation"], "rejected")
        self.assertEqual(result["error_code"], "position_answer_length")
        self.assertEqual(result["error_category"], "validation")
        self.assertIn("a répondu", result["text"])
        self.assertNotIn("Impossible de joindre", result["text"])

    def test_ollama_unreadable_generated_json_is_a_response_error(self):
        # A structured response is decoded by complete, before chess validation.
        result, events, _ = self.request("ollama", lambda _: httpx.Response(200, json={
            "message": {"content": ""}, "done_reason": "stop",
        }))
        self.assertTrue(events["llm.call"]["response_received"])
        self.assertEqual(result["error_category"], "response")
        self.assertIn("a répondu", result["text"])
        self.assertNotIn("Impossible de joindre", result["text"])

    def test_openrouter_generated_answer_and_reported_model(self):
        result, _, calls = self.request("openrouter", lambda _: httpx.Response(200, json={
            "model": "nvidia/nemotron-3.5-lightning",
            "choices": [{"message": {"content": '{"kind":"general","answer":"Un clouage limite les déplacements."}'}}],
        }), key="diagnostic-secret-sentinel", question="Qu’est-ce qu’un clouage ?")
        self.assertEqual(result["provider_requested"], "openrouter")
        self.assertEqual(result["provider_called"], "openrouter")
        self.assertEqual(result["provider_used"], "openrouter")
        self.assertEqual(result["model"], "nvidia/nemotron-3.5-lightning")
        self.assertEqual(result["text"], "Un clouage limite les déplacements.")
        self.assertEqual(calls[0].url.path, "/api/v1/chat/completions")
        self.assertEqual(calls[0].headers["authorization"], "Bearer diagnostic-secret-sentinel")
        payload = json.loads(calls[0].content)
        self.assertEqual(payload["model"], "nvidia/nemotron-3.5-lightning:free")
        self.assertEqual(payload["reasoning"], {"effort": "none"})

    def test_position_contract_rejects_shape_and_unknown_references(self):
        for data, rule in [
            ({}, "position_answer_shape"), ({"answer": True}, "position_answer_length"),
            ({"answer": "", "facts": [1]}, "position_answer_length"),
            ({"answer": "Développez vos pièces [[e1]]."}, "position_unknown_evidence"),
        ]:
            with self.subTest(rule=rule), self.assertRaises(SelectionRejected) as error:
                validate_position_answer(data, {}, guided=False)
            self.assertEqual(error.exception.rule, rule)


class OllamaConfigRegressionTest(unittest.IsolatedAsyncioTestCase):
    async def test_project_env_values_reach_the_backend_client(self):
        """Reproduce .env loading independently of the shell's current directory."""
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ):
            root = Path(directory)
            (root / ".env").write_text("OLLAMA_URL=http://127.0.0.1:11434\nOLLAMA_MODEL=qwen2.5:3b\n", encoding="utf-8")
            for key in ("OLLAMA_URL", "OLLAMA_MODEL"):
                os.environ.pop(key, None)
            with patch.object(main, "ROOT", root):
                main.load_config()
            client_type = httpx.AsyncClient
            seen, options_seen = [], []
            def handler(request):
                seen.append(request)
                return httpx.Response(200, json={"model": "qwen2.5:3b", "done_reason": "stop",
                    "message": {"content": "Un clouage restreint la mobilité d’une pièce."}})
            def client(**options):
                options_seen.append(options)
                return client_type(transport=httpx.MockTransport(handler), **options)
            with patch.object(llm_service.httpx, "AsyncClient", side_effect=client), self.assertLogs("uvicorn.error.coach", level="INFO") as logs:
                result = await llm_service.complete("ollama", [{"role": "user", "content": "Définis un clouage."}], None, task="general")
            self.assertTrue(result["answer"])
            self.assertEqual(str(seen[0].url), "http://127.0.0.1:11434/api/chat")
            payload = json.loads(seen[0].content)
            self.assertEqual(payload["model"], "qwen2.5:3b")
            self.assertFalse(payload["stream"])
            self.assertFalse(payload["think"])
            self.assertEqual(payload["options"]["num_ctx"], 8192)
            self.assertFalse(options_seen[0]["trust_env"])
            attempt = next(json.loads(row.getMessage()) for row in logs.records if json.loads(row.getMessage())["event"] == "llm.attempt")
            self.assertEqual(attempt["endpoint_port"], 11434)
            self.assertEqual(attempt["model_requested"], "qwen2.5:3b")


@unittest.skipUnless(os.getenv("LEARNCHESS_LIVE_OLLAMA") == "1", "Explicit opt-in for the real Ollama server")
class LiveOllamaConnectionTest(unittest.TestCase):
    def test_coach_receives_a_real_generated_response(self):
        """Real /api/coach, .env, HTTPX and Ollama; no model/transport mocks."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with TestClient(create_app(
                    Stockfish(engine_path()), conversational_enabled=True,
                    games=GameStore(root / "games.db"),
                    performance=PerformanceJobs(root / "performance.db", None, 15))) as client:
                with self.assertLogs("uvicorn.error.coach", level="INFO") as logs:
                    response = client.post("/api/coach", json={
                        "provider": "ollama", "mode": "direct", "question": "Qu’est-ce qu’un clouage ?"})
            self.assertEqual(response.status_code, 200)
            answer = response.json()
            events = [json.loads(record.getMessage()) for record in logs.records]
            attempts = [event for event in events if event["event"] == "llm.attempt"]
            successes = [event for event in events if event["event"] == "llm.call"
                         and event.get("provider_called") == "ollama" and event.get("outcome") == "success"
                         and event.get("http_status") == 200 and event.get("model_content_received")]
            self.assertTrue(successes, "No real generated response reached the backend")
            self.assertEqual(answer["provider_called"], "ollama")
            self.assertNotEqual(answer.get("error_category"), "network")
            if answer["status"] != "ok":
                self.assertEqual(answer.get("error_category"), "validation", answer)
                self.assertIn("a répondu", answer["text"])
            print("LIVE_OLLAMA " + json.dumps({
                "endpoint_host": attempts[0]["endpoint_host"], "endpoint_port": attempts[0]["endpoint_port"],
                "model_requested": attempts[0]["model_requested"], "model_reported": answer.get("model"),
                "trust_env": attempts[0]["trust_env"], "http_status": successes[-1]["http_status"],
                "model_content_received": successes[-1]["model_content_received"],
                "duration_ms": successes[-1]["duration_ms"], "coach_status": answer["status"],
                "error_category": answer.get("error_category")}, ensure_ascii=True))
