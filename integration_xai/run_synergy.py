"""Mesure la synergie XAI-Stockfish -> validateurs de test/ sur les scénarios de Mohamed.

Usage, depuis test/ :  python -m integration_xai.run_synergy [dossier_de_sortie]
Variables : XAI_STOCKFISH_DIR (dossier du dépôt XAI), STOCKFISH_PATH (moteur).
"""
import json
import os
import sys
import time
from pathlib import Path

import chess

from backend.chess_analysis import board_state
from backend.factual_validation import validate_conversation
from backend.response_validator import SelectionRejected

from .adapter import load_xai, to_evidence
from .scenarios import SCENARIOS


def verdict(text, board, evidence):
    try:
        validate_conversation(text, evidence, board, guided=False, general=False)
        return "accepté", None
    except SelectionRejected as error:
        return "rejeté", str(error)


def cross_check(ctx, board):
    """Compare les faits de base de XAI à ceux de test/ (chess_analysis.board_state)."""
    root = next((f["value"] for f in ctx["verified_facts"] if f["type"] == "board" and f["ply"] == 0), None)
    ours = board_state(board)
    gaps = []
    if root:
        if sorted(root["legal_moves"]) != sorted(ours["legal"]):
            gaps.append("coups légaux")
        if bool(root["in_check"]) != bool(ours["check"]):
            gaps.append("échec")
    for fact in ctx["verified_facts"]:
        value = fact.get("value") or {}
        if fact["type"] != "move" or fact.get("ply") != 1 or not value.get("fen_after"):
            continue
        after = board.copy()
        after.push(chess.Move.from_uci(value["uci"]))
        state, theirs = board_state(after), value.get("state") or {}
        if after.fen() != value["fen_after"]:
            gaps.append(f"FEN après {value['san']}")
        if sorted(theirs.get("legal_moves") or {}) != sorted(state["legal"]):
            gaps.append(f"réponses après {value['san']}")
    return gaps


def main(out_dir=None):
    ContextRequest, build_context, StockfishEngine, folder = load_xai()
    engine = None
    if os.getenv("STOCKFISH_PATH"):
        engine = StockfishEngine(path=os.environ["STOCKFISH_PATH"]).start()
    rows, summary = [], []
    try:
        for scenario in SCENARIOS:
            request = dict(scenario["request"])
            if request["mode"] == "engine_enriched" and engine is None:
                summary.append({"id": scenario["id"], "statut": "ignoré (pas de moteur)"})
                continue
            started = time.perf_counter()
            context = build_context(ContextRequest(**request), engine)
            ctx = context.model_dump(mode="json")
            elapsed = time.perf_counter() - started
            board = chess.Board(request["fen"])
            evidence = to_evidence(ctx)
            gaps = cross_check(ctx, board)
            for text, truth in scenario["claims"]:
                alone, why_alone = verdict(text, board, {})
                linked, why_linked = verdict(text, board, evidence)
                rows.append({"scenario": scenario["id"], "affirmation": text, "réalité": truth,
                             "test_seul": alone, "motif_seul": why_alone,
                             "test_avec_xai": linked, "motif_avec_xai": why_linked})
            summary.append({"id": scenario["id"], "statut": "ok", "temps_xai_s": round(elapsed, 3),
                            "preuves_xai": len(evidence), "écarts_faits": gaps,
                            "prompt_caractères": len(ctx.get("prompt_text") or "")})
    finally:
        if engine:
            engine.close()

    def correct(row, key):
        return (row[key] == "accepté") == (row["réalité"] == "vrai")
    score = {key: sum(correct(r, key) for r in rows) for key in ("test_seul", "test_avec_xai")}
    result = {"xai_dir": str(folder), "affirmations": len(rows), "décisions_correctes": score,
              "scénarios": summary, "détail": rows}
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if out_dir:
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        Path(out_dir, "synergie_xai.json").write_text(text, encoding="utf-8")
    print(text)
    return result


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
