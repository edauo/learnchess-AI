"""Synchronous, read-only checks used when Windows asyncio cannot start here."""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import chess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

import run_diagnostic as campaign
from backend.coach_orchestrator import intent, normalized
from backend.coach_intent import analysis_intent
from backend.conversation import scope, local_knowledge
from backend.chess_analysis import move_line
from backend.stockfish_service import score_data
import chess.engine
from rag.retriever import retrieve

OUT = HERE / "sync_traces.jsonl"


def main():
    if OUT.exists():
        OUT.unlink()
    uci = campaign.RawUciAdapter(campaign.engine_path(), depth=8)
    rows = []
    for scenario in campaign.SCENARIOS:
        board = campaign.position(scenario)
        pre_route = scope(scenario["question"], normalized(scenario["question"]))
        kind, guided, mentioned = intent(scenario["question"], scenario.get("mode", "auto"), "")
        analyzed_intent = analysis_intent(normalized(scenario["question"]), board.turn, kind)
        rag = retrieve(scenario["question"], with_scores=True)
        analysis = uci._search(board, count=1)[0]
        raw_moves = [chess.Move.from_uci(step["uci"]) for step in analysis["line"]]
        production_line = move_line(board, raw_moves)
        if production_line != analysis["line"]:
            raise AssertionError(f"Production move_line conversion differs for {scenario['id']}")
        score = analysis["score"]
        engine_score = chess.engine.Mate(score["mate"]) if score["mate"] is not None else chess.engine.Cp(score["cp"])
        production_score = score_data(engine_score)
        if production_score != score:
            raise AssertionError(f"Production score conversion differs for {scenario['id']}: {production_score} != {score}")
        replay = board.copy()
        for step in analysis["line"]:
            move = chess.Move.from_uci(step["uci"])
            if move not in replay.legal_moves or replay.san(move) != step["san"]:
                raise AssertionError(f"Illegal/mismatched PV in {scenario['id']}: {step}")
            replay.push(move)
        reference = None
        if scenario.get("reference_move"):
            move = board.parse_san(scenario["reference_move"])
            after = board.copy()
            after.push(move)
            reference = {"san": board.san(move), "uci": move.uci(), "legal": True,
                         "is_checkmate": after.is_checkmate(), "is_check": after.is_check()}
        local_rule = local_knowledge(normalized(scenario["question"]))
        trace = {
            "request_id": f"sync-{scenario['id']}", "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "scenario_id": scenario["id"], "question": scenario["question"],
            "history_received": scenario.get("history", []), "fen": board.fen(),
            "side_to_move": "white" if board.turn else "black",
            "route_classifier_scope": pre_route,
            "legacy_intent_classifier": {"kind": kind, "guided": guided, "moves": mentioned},
            "post_classifier_intent": {"kind": analyzed_intent.kind,
                                        "side": "white" if analyzed_intent.side else "black",
                                        "detail": analyzed_intent.detail,
                                        "explicit_side": analyzed_intent.explicit_side},
            "expected_reference": scenario["expected"], "reference_move_check": reference,
            "stockfish": {"parameters": {"mode": "UCI depth", "depth": 8, "threads": 1, "hash_mb": 32},
                          "raw_uci": uci.calls[-1]["raw_uci"], "python_converted": analysis,
                          "production_move_line_match": True, "production_score_data_match": True,
                          "pv_replay_legal": True},
            "rag_selected": [{"id": x["id"], "title": x.get("title"),
                              "relevance": x.get("relevance"), "text": x.get("text"),
                              "references": x.get("references")} for x in rag],
            "local_rule_answer_available": local_rule,
            "llm_attempted": False,
            "final_coach_answer": None,
            "execution_limit": "Async coach/API integration not run: Python 3.14 Windows loop initialization blocks in socket.accept before coach code executes.",
        }
        with OUT.open("a", encoding="utf-8") as file:
            file.write(json.dumps(trace, ensure_ascii=False) + "\n")
        rows.append({"id": scenario["id"], "scope": pre_route, "intent": kind,
                     "analysis_intent": analyzed_intent.kind,
                     "guided": guided, "best_move": analysis["line"][0]["san"] if analysis["line"] else None,
                     "score_white": analysis["score"], "depth": analysis["depth"],
                     "reference_move": reference, "rag_ids": [x["id"] for x in rag],
                     "legal_pv": True})
        print(json.dumps(rows[-1], ensure_ascii=False), flush=True)
    summary = {"engine": "Stockfish direct UCI", "depth": 8, "scenarios": rows,
               "provider_status": {"ollama": "unavailable: 127.0.0.1:11434 not listening",
                                   "openrouter": "endpoint unreachable from this runtime; no generations attempted"},
               "integration_status": "blocked before coach code by Python 3.14 Windows asyncio self-pipe initialization",
               "trace_file": str(OUT)}
    (HERE / "sync_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
