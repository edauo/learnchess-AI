import asyncio
import json
import os
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import AsyncMock, patch

import chess
import httpx

from backend import llm_service
from experiments.prompt_engineering.__main__ import check_isolation, parser
from experiments.prompt_engineering.evaluation import (
    RUBRIC, bootstrap, import_ratings, summarize, validate_rating,
)
from experiments.prompt_engineering.examples import EXAMPLES
from experiments.prompt_engineering.fixtures import ROOT, board_for, digest, validate_examples, validate_frozen
from experiments.prompt_engineering.prompts import build
from experiments.prompt_engineering.runner import generate, load_results, sanitized, save_result, validate_result
from experiments.prompt_engineering.scenarios import SCENARIOS
from experiments.prompt_engineering.selector import select
from experiments.prompt_engineering.viewer import export_html


def fixture_data():
    return json.loads((ROOT/"fixtures.json").read_text(encoding="utf-8"))


def measured_row(id="one", config="A", scenario="S01", repetition=1):
    return {"id": id, "provider": "ollama", "configuration": config, "scenario": scenario,
            "repetition": repetition, "category": "move", "status": "generated", "answer": "Texte de test",
            "model": "mock", "error": None, "latency_ms": 100, "automatic_flags": [],
            "examples": [], "parameters": {}, "fixture_hash": "test"}


class FixtureTest(unittest.TestCase):
    def test_twenty_reachable_positions_and_category_counts(self):
        from collections import Counter
        self.assertEqual(len(SCENARIOS), 20)
        self.assertEqual(Counter(row["category"] for row in SCENARIOS),
                         {"move": 4, "error": 2, "tactic": 2, "strategy": 3, "comparison": 3,
                          "objection": 3, "followup": 3})
        for scenario in SCENARIOS:
            board = board_for(scenario)
            self.assertTrue(board.is_valid(), scenario["id"])
            for san in scenario["candidates"]:
                self.assertIn(board.parse_san(san), board.legal_moves)

    def test_original_examples_are_legally_checked(self):
        validate_examples()
        self.assertGreaterEqual(len({example["category"] for example in EXAMPLES}), 10)
        self.assertGreaterEqual(len({example["style"] for example in EXAMPLES}), 6)
        broken = deepcopy(EXAMPLES)
        broken[0]["checks"][0]["targets"] = ["a8"]
        with patch("experiments.prompt_engineering.fixtures.EXAMPLES", broken), self.assertRaises(ValueError):
            validate_examples()

    def test_frozen_evidence_cannot_be_changed_silently(self):
        frozen = fixture_data()
        validate_frozen(frozen)
        frozen["scenarios"][0]["question"] = "Changement"
        with self.assertRaisesRegex(ValueError, "fixture_hash"):
            validate_frozen(frozen)


class SelectorTest(unittest.TestCase):
    def test_deterministic_relevant_and_diverse(self):
        for scenario in SCENARIOS:
            first = select(scenario)
            self.assertEqual(first, select(scenario))
            self.assertLessEqual(len(first), 3)
            self.assertEqual(len({row["id"] for row in first}), len(first))
        row = SCENARIOS[11]
        selected = select(row)
        self.assertIn("comparison", {example["category"] for example in selected})
        self.assertGreaterEqual(len({example["style"] for example in selected}), 2)

    def test_no_irrelevant_examples_or_level_only_match(self):
        row = deepcopy(SCENARIOS[0])
        row.update(category="weather", question="Quelle météo demain ?", concepts=[], history=[])
        self.assertEqual(select(row), [])

    def test_guided_selection_prefers_socratic_demonstration(self):
        self.assertEqual(select(SCENARIOS[-1])[0]["id"], "socratic_scan")


class PromptTest(unittest.IsolatedAsyncioTestCase):
    async def test_baseline_is_production_builder_exactly(self):
        scenario = fixture_data()["scenarios"][0]
        with patch.object(llm_service, "complete", new_callable=AsyncMock) as capture:
            from experiments.prompt_engineering.prompts import production_context
            await llm_service.explain("ollama", scenario["question"],
                                      analysis_context=production_context(scenario), passages=scenario["rag"])
        expected = capture.await_args.args[1]
        baseline, selected = await build(scenario, "A", "ollama")
        self.assertEqual(baseline, expected)
        self.assertEqual(selected, [])

    async def test_all_arms_share_facts_and_do_not_mutate_input(self):
        scenario = fixture_data()["scenarios"][11]
        saved = deepcopy(scenario)
        contexts = []
        for config in "ABCD":
            messages, ids = await build(scenario, config, "openrouter")
            payloads = [json.loads(message["content"]) for message in messages
                        if message["role"] == "user" and message["content"].startswith("{")]
            contexts.append(next(payload for payload in payloads if "preuves" in payload))
            self.assertEqual(ids, [] if config in "AB" else ids)
        self.assertTrue(all(context == contexts[0] for context in contexts))
        self.assertEqual(saved, scenario)
        again, _ = await build(scenario, "A", "openrouter")
        self.assertNotIn("démonstrations", json.dumps(again, ensure_ascii=False))

    async def test_fixed_is_fixed_and_dynamic_responds_to_context(self):
        data = fixture_data()["scenarios"]
        _, first = await build(data[0], "C", "ollama")
        _, second = await build(data[-1], "C", "ollama")
        self.assertEqual(first, second)
        _, dynamic = await build(data[-1], "D", "ollama")
        self.assertNotEqual(first, dynamic)

    async def test_guided_prompts_do_not_expose_current_solution(self):
        scenario = fixture_data()["scenarios"][-1]
        for config in "ABCD":
            messages, _ = await build(scenario, config, "ollama")
            payloads = [json.loads(message["content"]) for message in messages
                        if message["role"] == "user" and message["content"].startswith("{")]
            context = next(payload for payload in payloads if payload.get("mode") == "guided")
            self.assertNotIn("preuves", context)
            self.assertNotIn("coups_demandes", context)
            self.assertNotIn("Qxf7", json.dumps(context))


class TransportTest(unittest.IsolatedAsyncioTestCase):
    async def test_adapters_and_usage_are_reused_without_local_fallback(self):
        scenario = fixture_data()["scenarios"][9]
        bodies = []

        async def send(client, request, **kwargs):
            payload = json.loads(request.content)
            bodies.append(payload)
            if request.url.path.endswith("/api/chat"):
                return httpx.Response(200, request=request, json={
                    "model": "mock-local", "message": {"content": "Une position fermée demande des plans."},
                    "eval_count": 14, "done_reason": "stop"})
            return httpx.Response(200, request=request, json={
                "model": "mock-remote", "usage": {"completion_tokens": 14},
                "choices": [{"message": {"content": "Une position fermée demande des plans."}, "finish_reason": "stop"}]})

        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "not-a-real-secret"}), patch.object(
                httpx.AsyncClient, "send", send):
            for provider, model in (("ollama", "mock-local"), ("openrouter", "mock-remote")):
                row = await generate(scenario, "D", provider, 1, "test")
                self.assertEqual(row["status"], "generated")
                self.assertEqual(row["model"], model)
                self.assertIsNotNone(row["usage"])
                self.assertEqual(row["provider_called"], provider)
        self.assertNotIn("response_format", bodies[-1])

    async def test_network_failure_does_not_become_local_answer(self):
        scenario = fixture_data()["scenarios"][0]
        with patch.object(llm_service, "complete", side_effect=llm_service.LLMUnavailable("down", reason="ConnectError")):
            row = await generate(scenario, "A", "ollama", 1, "test")
        self.assertEqual(row["status"], "api_error")
        self.assertIsNone(row["answer"])
        self.assertEqual(row["error"], "ConnectError")

    def test_secret_sanitization_and_invalid_results(self):
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "sensitive-value-123"}):
            self.assertNotIn("sensitive-value-123", json.dumps(sanitized({
                "answer": "sensitive-value-123", "raw": 'clé "sensitive-value-123"'})))
        row = measured_row()
        row["answer"] = ""
        with self.assertRaises(ValueError):
            validate_result(row)

    def test_only_explicit_commands_allow_real_integrations(self):
        args = parser().parse_args(["campaign", "--output", "isolated"])
        self.assertFalse(args.allow_network)
        self.assertFalse(args.confirm_cost)


class EvaluationTest(unittest.TestCase):
    def test_blind_html_excludes_providers_and_experimental_demonstrations(self):
        with tempfile.TemporaryDirectory() as temp:
            save_result(temp, measured_row())
            export_html(fixture_data(), temp)
            text = (Path(temp)/"blind.html").read_text(encoding="utf-8")
            packet = json.loads(text.split('<script id="data" type="application/json">')[1].split("</script>")[0])
            self.assertTrue(packet["blind"])
            self.assertNotIn("provider", packet["rows"][0])
            self.assertNotIn("configuration", packet["rows"][0])
            self.assertNotIn("examples", packet)
            self.assertEqual(len(load_results(temp)), 1)

    def test_rating_rejects_wrong_packet_and_out_of_range_score(self):
        rating = {"scores": {key: value["max"] for key, value in RUBRIC.items()}, "critical": []}
        validate_rating(rating)
        rating["scores"]["accuracy"] = 30
        with self.assertRaises(ValueError):
            validate_rating(rating)

    def test_unrated_outputs_have_no_invented_scores(self):
        with tempfile.TemporaryDirectory() as temp:
            save_result(temp, measured_row())
            stats = summarize(temp)
            self.assertIsNone(stats["groups"][0]["score_mean"])
            self.assertIsNone(stats["groups"][0]["critical_error_rate"])

    def test_bootstrap_pairs_scenarios_and_critical_errors_preclude_success(self):
        with tempfile.TemporaryDirectory() as temp:
            for id, config, scenario in (("a1", "A", "S01"), ("d1", "D", "S01"),
                                         ("a2", "A", "S02"), ("d2", "D", "S02")):
                save_result(temp, measured_row(id, config, scenario))
            export_html(fixture_data(), temp)
            mapping = json.loads((Path(temp)/"review_key.json").read_text())
            ratings = []
            for blind_id, run_id in mapping.items():
                scores = {key: value["max"] for key, value in RUBRIC.items()}
                if run_id.startswith("a"):
                    scores["teaching"] -= 10
                ratings.append({"blind_id": blind_id, "scores": scores,
                                "critical": ["false_chess_claim"] if run_id == "d1" else []})
            packet = {"packet_id": (Path(temp)/"packet_id.txt").read_text(), "ratings": ratings}
            path = Path(temp)/"manual.json"
            path.write_text(json.dumps(packet))
            imported = import_ratings(temp, path)
            self.assertFalse(next(row for row in imported if row["run_id"] == "d1")["satisfactory"])
            comparison = summarize(temp)["comparisons"][0]
            self.assertEqual(comparison["paired_scenarios"], 2)
            self.assertEqual(comparison["mean_difference_points"], 10)
            self.assertEqual(comparison["bootstrap_95_scenario"], [10, 10])
        self.assertEqual(bootstrap([1, 3, 5]), bootstrap([1, 3, 5]))
        self.assertIsNone(bootstrap([1]))

    def test_html_escapes_script_payload(self):
        with tempfile.TemporaryDirectory() as temp:
            row = measured_row()
            row["answer"] = "</script><script>alert(1)</script>"
            save_result(temp, row)
            export_html(fixture_data(), temp)
            page = (Path(temp)/"comparison.html").read_text(encoding="utf-8")
            self.assertNotIn(row["answer"], page)

    def test_production_integrity(self):
        self.assertGreater(check_isolation(), 20)


if __name__ == "__main__":
    unittest.main()
