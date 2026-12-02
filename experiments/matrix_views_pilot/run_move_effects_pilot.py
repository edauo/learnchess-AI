"""Test whether Python-computed candidate-move outcomes ground Qwen's explanation."""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

import chess
import run_matrix_views_pilot as base


HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "move_effect_generations_400.jsonl"
SUMMARY = HERE / "move_effect_run_status_400.json"
CASES = {
    "V3_MAT": ["Qg7"],
    "V4_MAT_OU_PAT": ["Qg7", "Qf7"],
}
STYLES = ["structured_no_move_effects", "matrix_plus_move_effects",
          "natural_facts_plus_move_effects", "natural_facts_concise"]
SYSTEM_CONCISE = (
    "Tu es un coach d'echecs pedagogique. Reponds en francais en 2 phrases maximum. "
    "Explique la consequence du coup avec les faits Python fournis. N'invente aucune piece, "
    "case, reponse legale ou variante. Si les faits indiquent zero reponse legale, n'en "
    "propose aucune. Ne mentionne que les cases explicitement donnees. Si tu ne peux pas "
    "expliquer un motif au-dela des faits, dis-le simplement."
)


def move_effects(fen: str, san_moves: list[str]) -> list[dict]:
    board = chess.Board(fen)
    effects = []
    for requested in san_moves:
        move = board.parse_san(requested)
        played_san = board.san(move)
        after = board.copy()
        after.push(move)
        outcome = after.outcome()
        replies = [after.san(reply) for reply in list(after.legal_moves)[:20]]
        effects.append({
            "requested_move": requested,
            "canonical_san": played_san,
            "legal_in_current_position": True,
            "resulting_fen": after.fen(),
            "side_to_move_after": "white" if after.turn else "black",
            "opponent_in_check_after": after.is_check(),
            "checkmate_after": after.is_checkmate(),
            "stalemate_after": after.is_stalemate(),
            "legal_reply_count_after": after.legal_moves.count(),
            "sample_legal_replies_after": replies,
            "game_outcome_after": None if outcome is None else {
                "termination": outcome.termination.name,
                "winner": None if outcome.winner is None else ("white" if outcome.winner else "black"),
            },
        })
    return effects


def natural_cards(effects: list[dict]) -> str:
    lines = ["Constats calcules et verifies en rejouant chaque coup depuis la position initiale:"]
    for item in effects:
        move = item["canonical_san"]
        if item["checkmate_after"]:
            result = f"apres ce coup, le roi adverse est en echec, il a {item['legal_reply_count_after']} coup legal, et la partie se termine par echec et mat; gagnant: blancs."
        elif item["stalemate_after"]:
            result = f"apres ce coup, le roi adverse n'est pas en echec, il a {item['legal_reply_count_after']} coup legal, et la partie se termine par pat; resultat: nulle."
        else:
            result = (f"apres ce coup, echec={item['opponent_in_check_after']}, "
                      f"coups legaux adverses={item['legal_reply_count_after']}, "
                      f"issue={item['game_outcome_after']}.")
        lines.append(f"- {move}: coup legal; {result}")
    return "\n".join(lines)


def make_input(case: dict, style: str, effects: list[dict], board: chess.Board, facts: dict) -> str:
    question = case["question"]
    common_engine = (
        "Donnees Stockfish archivees pour exactement ce FEN:\n"
        + json.dumps(base.stockfish_summary(case), ensure_ascii=False, separators=(",", ":")) + "\n"
    )
    if style == "structured_no_move_effects":
        position = f"FEN: {case['fen']}\nFaits python-chess:\n" + json.dumps(
            facts, ensure_ascii=False, separators=(",", ":")) + "\n"
    elif style == "matrix_plus_move_effects":
        position = (
            "Matrice signee: +blanc, -noir; 1=pion, 2=cavalier, 3=fou, 4=tour, 5=dame, 6=roi; 0=vide.\n"
            f"Trait: {'blancs' if board.turn else 'noirs'}; droits de roque: {board.castling_xfen()}.\n"
            f"{base.numeric_matrix(board)}\nFaits python-chess:\n"
            + json.dumps(facts, ensure_ascii=False, separators=(",", ":"))
            + "\nEffets verifies des coups demandes:\n"
            + json.dumps(effects, ensure_ascii=False, separators=(",", ":")) + "\n"
        )
    else:
        position = (
            f"Position FEN: {case['fen']}\n"
            + natural_cards(effects) + "\n"
            + "Faits de position:\n"
            + json.dumps({"trait": facts["turn"], "pieces": facts["pieces"],
                          "echec_initial": facts["is_check"]}, ensure_ascii=False,
                         separators=(",", ":")) + "\n"
        )
    return position + common_engine + "Question exacte: " + question


def main():
    source_cases = {item["id"]: item for item in base.load_cases()}
    existing = set()
    if OUTPUT.exists():
        for line in OUTPUT.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
                existing.add((row["case_id"], row["input_style"], row["repeat"]))
            except (ValueError, KeyError):
                pass
    planned = sum(len(STYLES) * base.REPEATS for _ in CASES)
    status = {"model": base.MODEL, "provider": "Ollama local direct API",
              "endpoint": base.OLLAMA, "params": base.PARAMS, "repeats": base.REPEATS,
              "planned": planned, "completed_before_run": len(existing),
              "started_local": time.strftime("%Y-%m-%d %H:%M:%S")}
    SUMMARY.write_text(json.dumps(status, indent=2, ensure_ascii=False), encoding="utf-8")
    done = 0
    for case_id, candidate_sans in CASES.items():
        case = source_cases[case_id]
        board, facts = base.board_facts(case["fen"])
        effects = move_effects(case["fen"], candidate_sans)
        for style in STYLES:
            user_input = make_input(case, style, effects, board, facts)
            for repeat in range(1, base.REPEATS + 1):
                key = (case_id, style, repeat)
                if key in existing:
                    continue
                system_prompt = SYSTEM_CONCISE if style == "natural_facts_concise" else base.SYSTEM
                payload = {"model": base.MODEL,
                           "messages": [{"role": "system", "content": system_prompt},
                                        {"role": "user", "content": user_input}],
                           "stream": False,
                           "options": {**base.PARAMS, "seed": 20261127 + repeat}}
                record = {"request_id": f"{case_id}__{style}__r{repeat}",
                          "case_id": case_id, "fen": case["fen"],
                          "question_exact": case["question"], "input_style": style,
                          "repeat": repeat, "move_effects_computed_by_python": effects,
                          "system_prompt_exact": system_prompt, "user_input_exact": user_input,
                          "provider": "Ollama local direct API", "model": base.MODEL,
                          "parameters": payload["options"], "request_payload": payload,
                          "started_epoch": time.time()}
                req = urllib.request.Request(base.OLLAMA,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"}, method="POST")
                try:
                    with urllib.request.urlopen(req, timeout=240) as response:
                        raw = response.read().decode("utf-8", errors="replace")
                    parsed = json.loads(raw)
                    record.update({"raw_http_response_json": parsed,
                                   "raw_llm_text": parsed.get("message", {}).get("content"),
                                   "ollama_metrics": {key: parsed.get(key) for key in
                                       ("total_duration", "prompt_eval_count", "eval_count",
                                        "eval_duration")}})
                except Exception as error:  # persisted so the run can be resumed and audited
                    record["direct_call_error"] = repr(error)
                record["completed_epoch"] = time.time()
                with OUTPUT.open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps(record, ensure_ascii=False) + "\n")
                    stream.flush()
                existing.add(key)
                done += 1
                print(f"{done}: {case_id} | {style} | repeat {repeat} | "
                      f"{'OK' if 'raw_llm_text' in record else 'ERROR'}", flush=True)
    status.update({"completed_total": len(existing), "completed_this_run": done,
                   "finished_local": time.strftime("%Y-%m-%d %H:%M:%S")})
    SUMMARY.write_text(json.dumps(status, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(status, ensure_ascii=False))


if __name__ == "__main__":
    main()
