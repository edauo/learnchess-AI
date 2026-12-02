"""Run with: python -m experiments.prompt_engineering COMMAND."""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path

import httpx

from backend.main import load_config
from .evaluation import import_ratings, summarize
from .fixtures import ROOT, prepare, validate_frozen
from .runner import configured_model, execute, sanitized
from .viewer import export_html


def check_isolation():
    manifest = json.loads((ROOT/"production_manifest.json").read_text(encoding="utf-8"))
    project = ROOT.parents[1]
    changed = [name for name, expected in manifest.items()
               if not (project/name).exists() or hashlib.sha256((project/name).read_bytes()).hexdigest() != expected]
    if changed:
        raise ValueError("Fichiers de production modifiés depuis l’audit : " + ", ".join(changed))
    return len(manifest)


async def availability():
    result = {}
    async with httpx.AsyncClient(timeout=4, trust_env=False) as client:
        try:
            endpoint = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").strip().rstrip("/")
            response = await client.get(endpoint+"/api/tags")
            response.raise_for_status()
            model = configured_model("ollama")
            names = {row["name"] for row in response.json()["models"]}
            result["ollama"] = {"model": model, "installed": model in names, "local_cost": 0}
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
            result["ollama"] = {"model": configured_model("ollama"), "error": type(error).__name__}
    if not os.getenv("OPENROUTER_API_KEY", "").strip():
        result["openrouter"] = {"model": configured_model("openrouter"), "error": "openrouter_key_missing"}
    else:
        try:
            from urllib.parse import quote
            model = configured_model("openrouter")
            async with httpx.AsyncClient(timeout=6) as client:
                response = await client.get("https://openrouter.ai/api/v1/models/" + quote(model, safe="/:") + "/endpoints")
                response.raise_for_status()
                endpoints = response.json()["data"]["endpoints"]
            prices = [row.get("pricing", {}) for row in endpoints]
            free = bool(prices) and all(str(price.get("prompt")) in ("0", "0.0")
                                      and str(price.get("completion")) in ("0", "0.0") for price in prices)
            result["openrouter"] = {"model": model, "catalog_free": free,
                                    "note": "Le catalogue ne confirme pas le quota ni la disponibilité de génération."}
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
            result["openrouter"] = {"model": configured_model("openrouter"), "error": type(error).__name__}
    return sanitized(result)


def parser():
    result = argparse.ArgumentParser(description="Laboratoire isolé de prompting échiquéen")
    sub = result.add_subparsers(dest="command", required=True)
    sub.add_parser("audit")
    sub.add_parser("availability")
    sub.add_parser("plan")
    sub.add_parser("diagnose-ollama")
    freeze = sub.add_parser("prepare")
    freeze.add_argument("--output", type=Path, default=ROOT/"fixtures.json")
    for name in ("smoke", "campaign", "two-pass-smoke", "two-pass-targeted"):
        run = sub.add_parser(name)
        run.add_argument("--fixtures", type=Path, default=ROOT/"fixtures.json")
        run.add_argument("--output", type=Path, required=True)
        run.add_argument("--allow-network", action="store_true")
        run.add_argument("--confirm-cost", action="store_true")
        run.add_argument("--lab-ollama-url")
        run.add_argument("--configurations", nargs="+", choices=tuple("ABCDE"))
        run.add_argument("--scenarios", nargs="+")
        run.add_argument("--providers", nargs="+", choices=("ollama", "openrouter"), default=["ollama", "openrouter"])
    for name in ("export", "score", "stats"):
        command = sub.add_parser(name)
        command.add_argument("--output", type=Path, required=True)
        command.add_argument("--fixtures", type=Path, default=ROOT/"fixtures.json")
        if name == "score":
            command.add_argument("--ratings", type=Path, required=True)
    return result


async def main():
    args = parser().parse_args()
    if args.command == "audit":
        print(f"{check_isolation()} fichiers de production identiques à l’audit.")
        return
    load_config()
    if args.command == "plan":
        from .runner import configured_model
        from .fixtures import digest
        from .prompts import build
        check_isolation()
        data = json.loads((ROOT/"fixtures.json").read_text(encoding="utf-8"))
        validate_frozen(data)
        cells = []
        for scenario in data["scenarios"]:
            for provider in ("ollama", "openrouter"):
                for configuration in "ABCD":
                    messages, examples = await build(scenario, configuration, provider)
                    for repetition in range(1, 4):
                        cells.append({"scenario": scenario["id"], "provider": provider,
                                      "model": configured_model(provider), "configuration": configuration,
                                      "repetition": repetition, "examples": examples,
                                      "prompt_hash": digest(messages)})
        plan = {"fixture_hash": data["fixture_hash"], "calls_planned": len(cells), "cells": cells,
                "real_calls_made": 0, "cost_confirmation_required": True}
        (ROOT/"campaign_plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{len(cells)} cellules préparées, aucun appel fournisseur.")
        return
    if args.command == "diagnose-ollama":
        from .ollama_lab import diagnose
        result = sanitized(await diagnose())
        destination = ROOT/"results/ollama_two_pass_diagnostic.json"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    if args.command == "availability":
        print(json.dumps(await availability(), ensure_ascii=False, indent=2))
        return
    if args.command == "prepare":
        data = await prepare(args.output)
        print(f"20 scénarios vérifiés et figés. Empreinte {data['fixture_hash']}")
        return
    check_isolation()
    data = json.loads(args.fixtures.read_text(encoding="utf-8"))
    validate_frozen(data)
    if args.command in ("smoke", "campaign", "two-pass-smoke", "two-pass-targeted"):
        if not args.allow_network:
            raise ValueError("Les essais réels nécessitent --allow-network.")
        if args.command == "campaign" and not args.confirm_cost:
            raise ValueError("La campagne nécessite une confirmation de coût avec --confirm-cost.")
        args.output.mkdir(parents=True, exist_ok=True)
        from .ollama_lab import lab_endpoint
        with lab_endpoint(args.lab_ollama_url):
            if args.command == "smoke":
                await execute(data, args.output, scenarios=args.scenarios or ["S02", "S18"], providers=args.providers,
                              configurations=args.configurations or tuple("ABCD"), repetitions=1)
            elif args.command == "two-pass-smoke":
                await execute(data, args.output, scenarios=args.scenarios or ["S02", "S18"], providers=args.providers,
                              configurations=args.configurations or ("A", "D", "E"), repetitions=1)
            elif args.command == "two-pass-targeted":
                await execute(data, args.output, scenarios=args.scenarios or ["S06", "S12", "S15", "S19", "S20"],
                              providers=args.providers, configurations=args.configurations or ("E",), repetitions=1)
            else:
                await execute(data, args.output, providers=args.providers,
                              configurations=args.configurations or tuple("ABCD"))
        export_html(data, args.output)
    elif args.command == "export":
        export_html(data, args.output)
    elif args.command == "score":
        import_ratings(args.output, args.ratings)
        export_html(data, args.output)
    elif args.command == "stats":
        print(json.dumps(summarize(args.output), ensure_ascii=False, indent=2))
    check_isolation()


if __name__ == "__main__":
    asyncio.run(main())
