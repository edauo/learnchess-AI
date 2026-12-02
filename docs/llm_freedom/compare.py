"""Run both versions from the test directory: python -m docs.llm_freedom.compare before|after."""
import asyncio
import json
import os
import re
import sys
from pathlib import Path
from unittest.mock import patch

import chess
import httpx

from backend import coach_orchestrator
from backend.chess_analysis import position
from backend.coach_orchestrator import coach
from backend.main import load_config
from backend.provider_status import model_used, provider_called, public_answer
from backend.stockfish_service import Stockfish, engine_path

MOVES = "e2e4 e7e5 g1f3 b8c6 g2g3 g8f6 f3h4 f8e7".split()
QUESTIONS = [
    "Pourquoi ce coup ?", "Pourquoi pas Cf5 ?", "Quel est le plan ?",
    "Quelle est la menace ?", "Que se passe-t-il si je joue h3 ?",
    "Je ne suis pas convaincu.", "Explique plus simplement.", "Explique plus profondément.",
    "Donne-moi un indice.", "Pourquoi certains grands maîtres privilégient-ils les positions fermées ?",
]
ROOT = Path(__file__).resolve().parent


def safe(content):
    for name, value in os.environ.items():
        if value and any(word in name.upper() for word in ("KEY", "TOKEN", "SECRET", "PASSWORD")):
            content = content.replace(value, "[masqué]")
    return re.sub(r"(?i)bearer\s+\S+|\b(?:sk-|ghp_|eyJ)[\w.-]+", "[masqué]", content)


async def main(version):
    load_config()
    provider_list = sys.argv[2:] or ["local", "ollama", "openrouter"]
    original = httpx.AsyncClient.post
    board = position(chess.STARTING_FEN, MOVES)
    (ROOT.parent.parent / ".tmp").mkdir(exist_ok=True)
    path = ROOT.parent.parent / ".tmp" / (f"llm-freedom-{version}-{'-'.join(provider_list)}.jsonl")
    with path.open("w", encoding="utf-8") as output:
        for provider in provider_list:
            history = []
            engine = Stockfish(engine_path(), depth=int(os.getenv("STOCKFISH_DEPTH", "17")),
                               seconds=float(os.getenv("STOCKFISH_SECONDS", "0.45")))
            analyse = engine.analyse
            try:
                for question in QUESTIONS:
                    calls, searches, decisions = [], [], []

                    def decision(name, **fields):
                        decisions.append({"event": name, **fields})

                    async def trace(client, url, **kwargs):
                        payload = kwargs["json"]
                        item = {"model": payload["model"], "messages": payload["messages"],
                                "format": payload.get("format", payload.get("response_format"))}
                        calls.append(item)
                        response = await original(client, url, **kwargs)
                        item["status"] = response.status_code
                        if response.is_success:
                            data = response.json()
                            if provider == "ollama":
                                item.update(raw=data["message"]["content"], finish=data.get("done_reason"))
                            else:
                                choice = data["choices"][0]
                                item.update(raw=choice["message"]["content"], finish=choice.get("finish_reason"))
                        return response

                    async def search(snapshot, roots=None, **kwargs):
                        result = await analyse(snapshot, roots, **kwargs)
                        searches.append({"fen": snapshot.fen(), "roots": [m.uci() for m in roots or []],
                                         "depth": result["depth"], "score": result["score"],
                                         "line": [step["san"] for step in result["line"]]})
                        return result

                    provider_called.set(None)
                    model_used.set(None)
                    with (patch.object(httpx.AsyncClient, "post", trace), patch.object(engine, "analyse", search),
                          patch.object(coach_orchestrator, "event", decision)):
                        result = await coach(board, question, "auto", provider, engine, history=history)
                    public = public_answer(result, provider)
                    row = {"fen": board.fen(), "question": question, "provider": provider, "calls": calls,
                           "searches": searches, "decisions": decisions, "result": public}
                    output.write(safe(json.dumps(row, ensure_ascii=False)) + "\n")
                    output.flush()
                    print(provider, len(calls), len(searches), public["status"], public.get("error_code", ""), flush=True)
                    if public["status"] == "ok":
                        history = [*history, {"question": question, "answer": public["text"]}][-3:]
            finally:
                await engine.close()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
