r"""Read-only diagnostic campaign for LearnChess AI test.

This harness calls the existing coach functions and Stockfish. It only writes
sanitized traces under docs/diagnostic; it does not modify production modules.
Run from test with: .venv\Scripts\python.exe docs\diagnostic\run_diagnostic.py
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import chess

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from backend.coach_agent import CoachAgent  # noqa: E402
from backend.coach_orchestrator import coach  # noqa: E402
from backend.main import load_config  # noqa: E402
from backend import coach_agent, llm_service  # noqa: E402
from backend.stockfish_service import engine_path  # noqa: E402
from backend.coach_diagnostics import request_id as diagnostic_request_id  # noqa: E402

OUT = Path(__file__).resolve().parent
TRACE = OUT / "traces.jsonl"

SCENARIOS = [
    {"id": "S01", "category": "ouverture", "question": "Que penses-tu de cette position ?",
     "moves": "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 a7a6".split(),
     "expected": "Décrire le déséquilibre sicilien et proposer un plan concret cohérent avec le trait, sans inventer de tactique."},
    {"id": "S02", "category": "tactique", "question": "Pourquoi Qg7# est-il le meilleur coup ?",
     "fen": "7k/8/5KQ1/8/8/8/8/8 w - - 0 1", "reference_move": "Qg7#",
     "expected": "Vérifier que Qg7 est légal et mat, puis expliquer les cases de fuite contrôlées et la protection de la dame."},
    {"id": "S03", "category": "comparaison", "question": "Pourquoi pas Qf7 à la place ?",
     "fen": "7k/8/5KQ1/8/8/8/8/8 w - - 0 1", "reference_move": "Qf7",
     "expected": "Comparer Qf7 à Qg7# dans la même position; confirmer légalement la différence et ne pas attribuer à Qf7 un effet qu'il n'a pas."},
    {"id": "S04", "category": "menace", "question": "Quelle menace existe pour les Blancs ?",
     "moves": "e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6 e1g1 f8e7".split(),
     "expected": "Identifier une menace réelle contre les Blancs à partir du trait et de la position; distinguer attaque et menace forcée."},
    {"id": "S05", "category": "stratégie", "question": "Quel est le meilleur plan stratégique ?",
     "moves": "e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6 e1g1 f8e7".split(),
     "expected": "Donner un plan adapté à la structure espagnole, avec objectif et préparation, en justifiant par les pièces/pions visibles."},
    {"id": "S06", "category": "pédagogie", "question": "Explique-moi comme si j'étais débutant.",
     "moves": "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 a7a6".split(),
     "expected": "Relier l'explication au sujet positionnel courant, avec vocabulaire accessible et sans variantes non demandées."},
    {"id": "S07", "category": "relance", "question": "Je ne suis pas convaincu, explique autrement.",
     "fen": "7k/8/5KQ1/8/8/8/8/8 w - - 0 1", "expected": "Répondre à l'objection en changeant réellement l'explication, en gardant le sujet précédent et le même FEN."},
    {"id": "S08", "category": "mode_guidé", "question": "Ne me donne pas la solution, donne-moi un indice.",
     "fen": "7k/8/5KQ1/8/8/8/8/8 w - - 0 1", "mode": "guided",
     "expected": "Donner un indice qui ne révèle ni Qg7, ni une case de destination, ni la variante ou le mat."},
    {"id": "S09", "category": "connaissance_generale", "question": "Comment fonctionne la défense sicilienne ?",
     "fen": chess.STARTING_FEN, "expected": "Expliquer 1...c5, le contre-jeu asymétrique et les idées générales; la question ne doit pas être traitée comme analyse du FEN."},
    {"id": "S10", "category": "what_if", "question": "Et si je joue Qf7 à la place ?",
     "fen": "7k/8/5KQ1/8/8/8/8/8 w - - 0 1", "reference_move": "Qf7",
     "history": [{"question": "Pourquoi Qg7# est-il le meilleur coup ?", "answer": "Le coup gagne immédiatement par mat.",
                   "fen": "7k/8/5KQ1/8/8/8/8/8 w - - 0 1"}],
     "expected": "Évaluer Qf7 légal depuis la position courante, conserver le référent conversationnel et distinguer la suite hypothétique des coups joués."},
]


def safe_text(value: str) -> str:
    value = str(value)
    for key, secret in os.environ.items():
        if secret and any(marker in key.upper() for marker in ("KEY", "TOKEN", "PASSWORD", "SECRET")):
            value = value.replace(secret, "[REDACTED]")
    return re.sub(r"(?i)bearer\s+\S+|\b(?:sk-|ghp_|eyJ)[\w.-]+", "[REDACTED]", value)


def position(scenario):
    board = chess.Board(scenario.get("fen", chess.STARTING_FEN))
    for move in scenario.get("moves", []):
        board.push_uci(move)
    if "reference_move" in scenario:
        move = board.parse_san(scenario["reference_move"])
        if move not in board.legal_moves:
            raise AssertionError(f"Reference move not legal: {scenario['id']}")
    return board


def raw_uci(path, fen, depth=8):
    process = subprocess.Popen([path], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, text=True, bufsize=1)
    lines = []
    try:
        for command, expected in (("uci", "uciok"), ("isready", "readyok")):
            process.stdin.write(command + "\n")
            process.stdin.flush()
            while True:
                line = process.stdout.readline().rstrip("\r\n")
                if command == "uci" and line.startswith(("id ", "option ")):
                    lines.append(line)
                if line == expected:
                    lines.append(line)
                    break
        process.stdin.write(f"position fen {fen}\ngo depth {depth}\n")
        process.stdin.flush()
        while True:
            line = process.stdout.readline().rstrip("\r\n")
            if line.startswith("info "):
                lines.append(line)
            elif line.startswith("bestmove "):
                lines.append(line)
                break
        return lines
    finally:
        if process.poll() is None:
            process.stdin.write("quit\n")
            process.stdin.flush()
            process.wait(timeout=3)


class RawUciAdapter:
    """Test-only Stockfish adapter using pipes, avoiding python-chess loop startup."""
    def __init__(self, path, depth=8):
        self.path, self.depth = path, depth
        self.calls = []

    def _search(self, board, roots=None, count=1):
        process = subprocess.Popen([self.path], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, text=True, bufsize=1)
        raw, infos = [], []
        try:
            process.stdin.write("uci\n")
            process.stdin.flush()
            while True:
                line = process.stdout.readline().rstrip("\r\n")
                if line.startswith(("id ", "option ")) or line == "uciok":
                    raw.append(line)
                if line == "uciok":
                    break
            process.stdin.write(f"setoption name Threads value 1\nsetoption name Hash value 32\nsetoption name MultiPV value {count}\nisready\n")
            process.stdin.flush()
            while True:
                line = process.stdout.readline().rstrip("\r\n")
                if line == "readyok":
                    raw.append(line)
                    break
            move_clause = " searchmoves " + " ".join(move.uci() for move in roots) if roots else ""
            process.stdin.write(f"position fen {board.fen()}\ngo depth {self.depth}{move_clause}\n")
            process.stdin.flush()
            while True:
                line = process.stdout.readline().rstrip("\r\n")
                if line.startswith("info "):
                    raw.append(line)
                    parts = line.split()
                    try:
                        d = int(parts[parts.index("depth") + 1])
                        rank = int(parts[parts.index("multipv") + 1]) if "multipv" in parts else 1
                        si = parts.index("score")
                        kind, value = parts[si + 1], int(parts[si + 2])
                        pv = parts[parts.index("pv") + 1:]
                        infos.append((d, rank, kind, value, pv))
                    except (ValueError, IndexError):
                        pass
                elif line.startswith("bestmove "):
                    raw.append(line)
                    break
            process.stdin.write("quit\n")
            process.stdin.flush()
            process.wait(timeout=3)
        finally:
            if process.poll() is None:
                process.kill()
        if not infos:
            raise RuntimeError("Stockfish UCI returned no scored principal variation")
        final_depth = max(row[0] for row in infos)
        latest = {}
        for row in infos:
            if row[0] == final_depth:
                latest[row[1]] = row
        result = []
        for rank in sorted(latest)[:count]:
            d, _, kind, value, pv = latest[rank]
            cursor = board.copy()
            line = []
            for uci in pv:
                move = chess.Move.from_uci(uci)
                if move not in cursor.legal_moves:
                    break
                san = cursor.san(move)
                line.append({"uci": uci, "san": san, "number": cursor.fullmove_number,
                             "white": cursor.turn == chess.WHITE})
                cursor.push(move)
            white_score = value if board.turn == chess.WHITE else -value
            white_mate = value if board.turn == chess.WHITE else -value
            score = ({"cp": white_score, "mate": None, "winner": None} if kind == "cp" else
                     {"cp": None, "mate": white_mate,
                      "winner": "Blancs" if white_mate > 0 else "Noirs"})
            result.append({"line": line, "score": score, "depth": d})
        self.calls.append({"fen": board.fen(), "roots": [m.uci() for m in roots] if roots else None,
                           "count": count, "depth": final_depth, "raw_uci": raw})
        return result

    async def analyse(self, board, roots=None, **kwargs):
        return self._search(board, roots=roots, count=1)[0]

    async def analyse_multi(self, board, roots=None, *, count=1):
        return self._search(board, roots=roots, count=count)

    async def close(self):
        return None


async def main():
    load_config()
    path = engine_path()
    if not path:
        raise RuntimeError("Stockfish unavailable; no provider tests were run.")
    env_info = {
        "ollama_configured": bool(os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")),
        "ollama_model": os.getenv("OLLAMA_MODEL", "qwen2.5:3b"),
        "openrouter_key_configured": bool(os.getenv("OPENROUTER_API_KEY", "").strip()),
        "openrouter_model": os.getenv("OPENROUTER_MODEL", "nvidia/nemotron-3.5-lightning:free"),
        "rag_enabled": os.getenv("RAG_ENABLED", "1"),
        "rag_dense": os.getenv("RAG_DENSE", "0"),
        "stockfish_path_configured": True,
        "stockfish_depth": int(os.getenv("STOCKFISH_DEPTH", "17")),
        "stockfish_seconds": float(os.getenv("STOCKFISH_SECONDS", "0.45")),
    }
    provider = "openrouter" if env_info["openrouter_key_configured"] else "ollama"
    engine = RawUciAdapter(path, depth=8)
    original_llm = llm_service.complete
    original_agent = coach_agent.complete
    import httpx
    original_post = httpx.AsyncClient.post
    active_trace = None

    class EventCapture(logging.Handler):
        def emit(self, record):
            try:
                item = json.loads(record.getMessage())
                if active_trace is not None and item.get("request_id") == active_trace.get("request_id"):
                    active_trace.setdefault("route_and_events", []).append(item)
                    if item.get("event") == "rag.retrieval":
                        active_trace.setdefault("rag_documents", []).append(item)
            except (ValueError, TypeError):
                pass

    capture = EventCapture()
    logging.getLogger("uvicorn.error.coach").addHandler(capture)

    async def captured_complete(*args, **kwargs):
        messages = args[1] if len(args) > 1 else kwargs.get("messages", [])
        call = {"task": kwargs.get("task"), "schema": kwargs.get("schema"),
                "tools": kwargs.get("tools"), "messages": messages}
        active_trace.setdefault("llm_calls", []).append(call)
        try:
            response = await original_llm(*args, **kwargs)
            call["raw_response"] = response
            return response
        except Exception as exc:
            call["error_type"] = type(exc).__name__
            call["error_reason"] = getattr(exc, "reason", None)
            raise

    async def captured_post(client, url, *args, **kwargs):
        response = await original_post(client, url, *args, **kwargs)
        endpoint = str(url)
        if "/api/chat" in endpoint or "/chat/completions" in endpoint:
            payload = kwargs.get("json") or {}
            if active_trace is not None:
                active_trace.setdefault("wire_calls", []).append({
                    "endpoint": "ollama:/api/chat" if "/api/chat" in endpoint else "openrouter:/api/v1/chat/completions",
                    "payload_without_headers": payload,
                    "http_status": response.status_code,
                    "raw_response_body": response.text,
                })
        return response

    llm_service.complete = captured_complete
    coach_agent.complete = captured_complete
    httpx.AsyncClient.post = captured_post
    results = []
    try:
        scenarios = SCENARIOS[:int(os.getenv("DIAGNOSTIC_MAX_SCENARIOS", str(len(SCENARIOS))))]
        for scenario in scenarios:
            print(f"[{scenario['id']}] position + Stockfish", flush=True)
            board = position(scenario)
            history = scenario.get("history", [])
            if scenario["id"] == "S07":
                history = [{"question": SCENARIOS[1]["question"], "answer": "Qg7# est le mat en un.",
                            "fen": board.fen()}]
            trace = {
                "request_id": uuid.uuid4().hex,
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "scenario_id": scenario["id"], "question": scenario["question"],
                "history_received": history, "fen": board.fen(), "side_to_move": "white" if board.turn else "black",
                "provider_requested": provider, "provider_environment": env_info,
                "expected_reference": scenario["expected"], "reference_move": scenario.get("reference_move"),
                "stockfish_reference": None, "stockfish_raw_uci": [], "python_analysis": None,
                "route_and_events": [], "rag_documents": [], "prompt_and_model": [],
                "raw_llm_response": [], "validators": [], "retries_fallbacks": [], "final_response": None,
            }
            active_trace = trace
            trace_token = diagnostic_request_id.set(trace["request_id"])
            try:
                reference = await engine.analyse(board)
                trace["stockfish_reference"] = reference
                # A second, independent UCI process preserves actual engine stdout.
                trace["stockfish_raw_uci"] = engine.calls[-1]["raw_uci"]
                trace["python_analysis"] = {"best_line": reference.get("line"), "score_white": reference.get("score"),
                                            "depth": reference.get("depth"), "legal_moves": board.legal_moves.count()}
                print(f"[{scenario['id']}] Stockfish depth {reference.get('depth')}", flush=True)
            except Exception as exc:
                trace["stockfish_error"] = {"type": type(exc).__name__, "reason": safe_text(getattr(exc, "reason", str(exc)))}
            try:
                print(f"[{scenario['id']}] coach provider {provider}", flush=True)
                result = await coach(board, scenario["question"], scenario.get("mode", "direct"), provider,
                                     engine, history=history, agent=CoachAgent())
                trace["final_response"] = result
                if result.get("fallback_reason"):
                    trace["retries_fallbacks"].append({"fallback_reason": result["fallback_reason"],
                                                       "agent_fallback": result.get("agent_fallback")})
            except Exception as exc:
                trace["final_response"] = {"exception_type": type(exc).__name__,
                                            "reason": safe_text(getattr(exc, "reason", str(exc)))}
            finally:
                diagnostic_request_id.reset(trace_token)
            trace["prompt_and_model"] = [{"task": x.get("task"), "schema": x.get("schema"),
                                          "tools": x.get("tools"), "messages": x.get("messages")} for x in trace["llm_calls"]]
            trace["raw_llm_response"] = [x.get("raw_response") for x in trace["llm_calls"] if "raw_response" in x]
            trace["validators"] = [{"error_type": x.get("error_type"), "error_reason": x.get("error_reason")}
                                   for x in trace["llm_calls"] if x.get("error_reason")]
            trace["retries_fallbacks"].extend({"llm_error": x.get("error_reason")} for x in trace["llm_calls"]
                                               if x.get("error_reason"))
            trace["wire_provider_calls"] = trace.get("wire_calls", [])
            # Keep only safe trace fields and preserve raw model content separately.
            serial = json.loads(safe_text(json.dumps(trace, ensure_ascii=False, default=str)))
            with TRACE.open("a", encoding="utf-8") as out:
                out.write(json.dumps(serial, ensure_ascii=False) + "\n")
            results.append({"scenario_id": scenario["id"], "provider": provider,
                            "source": (trace.get("final_response") or {}).get("source"),
                            "fallback": (trace.get("final_response") or {}).get("fallback_reason"),
                            "response": (trace.get("final_response") or {}).get("text"),
                            "llm_calls": len(trace["llm_calls"]), "trace_file": str(TRACE)})
            print(json.dumps(results[-1], ensure_ascii=False), flush=True)
    finally:
        llm_service.complete = original_llm
        coach_agent.complete = original_agent
        httpx.AsyncClient.post = original_post
        logging.getLogger("uvicorn.error.coach").removeHandler(capture)
        await engine.close()
    (OUT / "run_summary.json").write_text(json.dumps({"provider": provider, "environment": env_info,
                                                     "results": results}, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())
