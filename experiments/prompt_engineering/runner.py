"""One real provider call per cell, using the unchanged production transport."""
import asyncio
import hashlib
import json
import os
import re
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import httpx

from backend import llm_service
from backend.provider_status import model_used, provider_called
from backend.response_validator import (
    SelectionRejected, validate_discussion, validate_opening_examples, validate_position_answer,
)

from .fixtures import digest
from .prompts import build

CRITICAL = ("false_chess_claim", "invented_variation", "off_topic", "repetition",
            "context_loss", "guided_disclosure")


def sanitized(value):
    text = json.dumps(value, ensure_ascii=False)
    for name, secret in os.environ.items():
        if len(secret) > 5 and any(word in name.upper() for word in ("KEY", "TOKEN", "PASSWORD", "SECRET")):
            # Work on the serialized representation as well as literal values.
            text = text.replace(json.dumps(secret, ensure_ascii=False)[1:-1], "[masqué]")
    text = re.sub(r"(?i)bearer\s+[^\s\"\\]+|\b(?:sk-|ghp_|eyJ)[\w.-]+", "[masqué]", text)
    return json.loads(text)


def configured_model(provider):
    return os.getenv("OLLAMA_MODEL", "qwen2.5:3b").strip() if provider == "ollama" else os.getenv(
        "OPENROUTER_MODEL", "nvidia/nemotron-3.5-lightning:free").strip()


def automatic_checks(answer, scenario):
    flags = []
    try:
        if scenario["general"]:
            validate_discussion(answer)
            validate_opening_examples(answer)
        else:
            validate_position_answer(answer, scenario["evidence"], guided=scenario["mode"] == "guided",
                                     position_fen=scenario["fen"])
    except SelectionRejected as error:
        flags.append({"rule": error.rule, "source": "production_validator", "confirmed_by_human": False})
    for turn in scenario["history"]:
        if answer.strip() == turn["answer"].strip():
            flags.append({"rule": "exact_repetition", "source": "lab", "confirmed_by_human": False})
    return flags


@contextmanager
def observe_transport(metadata):
    original = httpx.AsyncClient.post

    async def record(client, url, **kwargs):
        payload = kwargs.get("json", {})
        # No URL, authorization header or response error body is captured.
        metadata["parameters"] = {key: payload[key] for key in
            ("options", "temperature", "max_tokens", "think", "reasoning") if key in payload}
        started = perf_counter()
        response = await original(client, url, **kwargs)
        metadata["request_ms"] = round((perf_counter() - started) * 1000)
        metadata["http_status"] = response.status_code
        if response.is_success:
            body = response.json()
            if "choices" in body:
                metadata["usage"] = body.get("usage")
                metadata["finish_reason"] = body["choices"][0].get("finish_reason")
                metadata["raw_answer"] = body["choices"][0]["message"].get("content")
            else:
                metadata["usage"] = {key: body[key] for key in ("prompt_eval_count", "eval_count") if key in body}
                metadata["finish_reason"] = body.get("done_reason")
                metadata["raw_answer"] = body.get("message", {}).get("content")
                if isinstance(body.get("eval_duration"), int):
                    metadata["provider_generation_ms"] = round(body["eval_duration"]/1_000_000)
            metadata["reported_model"] = body.get("model")
        return response

    with patch.object(httpx.AsyncClient, "post", record):
        yield


def result_identity(scenario, configuration, provider, repetition, fixture_hash, messages):
    identity = {"scenario": scenario["id"], "configuration": configuration, "provider": provider,
                "repetition": repetition, "fixture_hash": fixture_hash, "prompt_hash": digest(messages),
                "requested_model": configured_model(provider)}
    if configuration == "E":
        here = Path(__file__).parent
        identity["pipeline_hash"] = digest({
            name: (here/name).read_text(encoding="utf-8-sig")
            for name in ("two_pass.py", "experimental_verifier.py", "facts_two_pass.py", "examples_two_pass.py")
        })
    return identity


async def generate(scenario, configuration, provider, repetition, fixture_hash):
    messages, selected = await build(scenario, configuration, provider)
    identity = result_identity(scenario, configuration, provider, repetition, fixture_hash, messages)
    row = {**identity, "id": digest(identity)[:24], "started_utc": datetime.now(timezone.utc).isoformat(),
           "category": scenario["category"],
           "examples": selected, "context_hash": digest({
               key: scenario[key] for key in ("fen", "history", "evidence", "rag", "level", "mode")}),
           "parameters": {}, "model": None, "answer": None, "raw_answer": None, "usage": None,
           "status": "api_error", "error": None, "automatic_flags": []}
    started = perf_counter()
    model_token = model_used.set(None)
    provider_token = provider_called.set(None)
    try:
        if configuration == "E":
            from .two_pass import run

            async def call_pass(stage, prompts, schema):
                metadata = {"stage": stage, "prompt_hash": digest(prompts), "usage": None}
                tick = perf_counter()
                token = model_used.set(None)
                try:
                    with observe_transport(metadata):
                        response = await llm_service.complete(provider, prompts, schema,
                            task="general" if scenario["general"] else "position")
                    return response, metadata
                except (llm_service.LLMUnavailable, TimeoutError, asyncio.CancelledError) as error:
                    metadata["error"] = error.reason if isinstance(error, llm_service.LLMUnavailable) else type(error).__name__
                    row["passes"].append(metadata)
                    raise
                finally:
                    metadata["latency_ms"] = round((perf_counter() - tick)*1000)
                    metadata["model"] = model_used.get()
                    model_used.reset(token)

            await run(scenario, provider, row, caller=call_pass)
            row["usage"] = sum_usage([entry.get("usage") for entry in row["passes"]])
            row["parameters"] = row["passes"][0].get("parameters", {}) if row["passes"] else {}
        else:
            with observe_transport(row):
                response = await llm_service.complete(provider, messages, None,
                    task="general" if scenario["general"] else "position")
            answer = response.get("answer") if isinstance(response, dict) else response
            if not isinstance(answer, str) or not answer.strip():
                row["error"] = "empty_or_invalid_answer"
            else:
                from .experimental_verifier import verify
                row["answer"] = answer
                row["automatic_flags"] = automatic_checks(answer, scenario)
                row["final_verification"] = verify(answer, scenario)
                row["status"] = "truncated" if row.get("finish_reason") == "length" else "generated"
    except llm_service.LLMUnavailable as error:
        row["error"] = error.reason
    except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as error:
        row["error"] = type(error).__name__
    finally:
        if configuration == "E":
            row["usage"] = sum_usage([entry.get("usage") for entry in row.get("passes", [])])
            row["models_per_pass"] = [entry.get("model") for entry in row.get("passes", [])]
            row["model"] = next((name for name in reversed(row["models_per_pass"]) if name), None)
        else:
            row["model"] = model_used.get() or row.get("reported_model")
        row["provider_called"] = provider_called.get()
        row["latency_ms"] = round((perf_counter() - started) * 1000)
        model_used.reset(model_token)
        provider_called.reset(provider_token)
    validate_result(row)
    return sanitized(row)


def sum_usage(usages):
    available = [usage for usage in usages if isinstance(usage, dict)]
    if not available:
        return None
    return {key: sum(usage[key] for usage in available if isinstance(usage.get(key), (int, float)))
            for key in ("prompt_tokens", "completion_tokens", "total_tokens", "cost", "prompt_eval_count", "eval_count")
            if any(isinstance(usage.get(key), (int, float)) for usage in available)}


def validate_result(row):
    if row["provider"] not in ("ollama", "openrouter") or row["configuration"] not in ("A", "B", "C", "D", "E"):
        raise ValueError("invalid_result_identity")
    if row["status"] not in ("generated", "truncated", "api_error", "validation_error"):
        raise ValueError("invalid_result_status")
    if row["status"] == "generated" and (not isinstance(row["answer"], str) or not row["answer"].strip()):
        raise ValueError("invalid_generated_answer")
    if row["status"] == "api_error" and not row["error"]:
        raise ValueError("error_code_required")
    if row["status"] == "validation_error" and (not row["error"] or row["answer"] is not None):
        raise ValueError("rejected_answer_cannot_be_delivered")
    if row["latency_ms"] < 0 or row["repetition"] < 1:
        raise ValueError("invalid_measurement")


def save_result(folder, row):
    validate_result(row)
    destination = Path(folder)/"runs"/(row["id"] + ".json")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise ValueError("result_exists")
    temporary = destination.with_suffix(".tmp")
    temporary.write_text(json.dumps(sanitized(row), ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(destination)


def load_results(folder):
    rows = [json.loads(path.read_text(encoding="utf-8")) for path in sorted((Path(folder)/"runs").glob("*.json"))]
    for row in rows:
        validate_result(row)
    return rows


async def execute(data, folder, *, scenarios=None, providers=("ollama", "openrouter"),
                  configurations=("A", "B", "C", "D"), repetitions=3):
    import random
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    chosen = [row for row in data["scenarios"] if scenarios is None or row["id"] in scenarios]
    if not chosen or scenarios and set(scenarios) != {row["id"] for row in chosen}:
        raise ValueError("scenario_not_found")
    temperature, tokens = llm_service.generation_settings()
    plan = {"fixture_hash": data["fixture_hash"], "scenarios": [row["id"] for row in chosen],
            "providers": list(providers), "configurations": list(configurations), "repetitions": repetitions,
            "expected_attempts": len(chosen)*len(providers)*len(configurations)*repetitions,
            "models": {provider: configured_model(provider) for provider in providers},
            "temperature": temperature, "max_tokens": tokens,
            "production_manifest": json.loads((Path(__file__).parent/"production_manifest.json").read_text(encoding="utf-8"))}
    plan = sanitized(plan)
    plan_file = folder/"plan.json"
    if plan_file.exists() and json.loads(plan_file.read_text(encoding="utf-8")) != plan:
        raise ValueError("incompatible_resume")
    plan_file.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    jobs = [(scenario, provider, config, repetition)
            for scenario in chosen for provider in providers for config in configurations
            for repetition in range(1, repetitions+1)]
    # Never mix records from a different prompt, model or fixture into a resume.
    expected_ids = set()
    for scenario, provider, config, repetition in jobs:
        messages, _ = await build(scenario, config, provider)
        identity = result_identity(scenario, config, provider, repetition, data["fixture_hash"], messages)
        expected_ids.add(digest(identity)[:24])
    if any(row["id"] not in expected_ids for row in load_results(folder)):
        raise ValueError("incompatible_result_set")
    random.Random(219).shuffle(jobs)
    for scenario, provider, config, repetition in jobs:
        messages, _ = await build(scenario, config, provider)
        identity = result_identity(scenario, config, provider, repetition, data["fixture_hash"], messages)
        if (folder/"runs"/(digest(identity)[:24]+".json")).exists():
            continue
        row = await generate(scenario, config, provider, repetition, data["fixture_hash"])
        save_result(folder, row)
        print(f"{provider} {config} {scenario['id']} r{repetition} {row['status']} {row['error'] or ''}", flush=True)
    return load_results(folder)
