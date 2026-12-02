"""Isolated input-format pilot; talks directly to Ollama, never to production code."""
from __future__ import annotations

import json
import time
import urllib.request
import urllib.error
from pathlib import Path

import chess


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
SOURCE = PROJECT / "TEST_14_PYTHON_VERIFIE_FACTS" / "01_FACTS_VERIFIES.json"
OUTPUT = HERE / "generations_controlled_400.jsonl"
SUMMARY = HERE / "run_status_controlled_400.json"
OLLAMA = "http://127.0.0.1:11434/api/chat"
MODEL = "qwen2.5:3b"
REPEATS = 2
PARAMS = {"temperature": 0.2, "top_p": 0.9, "num_predict": 400, "num_ctx": 4096}

PIECE_ID = {
    chess.PAWN: 1,
    chess.KNIGHT: 2,
    chess.BISHOP: 3,
    chess.ROOK: 4,
    chess.QUEEN: 5,
    chess.KING: 6,
}
PIECE_FR = {
    chess.PAWN: "pion", chess.KNIGHT: "cavalier", chess.BISHOP: "fou",
    chess.ROOK: "tour", chess.QUEEN: "dame", chess.KING: "roi",
}
MATERIAL = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3,
            chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
SYSTEM = (
    "Tu es un coach d'echecs pedagogique. Reponds directement a la question et adapte "
    "l'explication aux preuves fournies. N'invente ni piece, ni coup, ni menace, ni "
    "variante. Si une conclusion n'est pas etablie par les donnees, dis-le clairement. "
    "La variante Stockfish est une ligne de jeu, pas une suite forcee sauf preuve de mat."
)


def load_cases():
    raw = json.loads(SOURCE.read_text(encoding="utf-8"))
    wanted = ["V1_CARO", "V2_ESPAGNOLE", "V3_MAT", "V4_MAT_OU_PAT", "V5_E4_ECHEC"]
    return [case for case in raw["cases"] if case["id"] in wanted]


def board_facts(fen: str) -> tuple[chess.Board, dict]:
    board = chess.Board(fen)
    pieces = []
    material = {"white": 0, "black": 0}
    for square, piece in sorted(board.piece_map().items()):
        pieces.append({"square": chess.square_name(square),
                       "color": "white" if piece.color else "black",
                       "piece": PIECE_FR[piece.piece_type]})
        material["white" if piece.color else "black"] += MATERIAL[piece.piece_type]
    legal_san = [board.san(move) for move in list(board.legal_moves)[:16]]
    outcome = board.outcome()
    facts = {
        "turn": "white" if board.turn else "black",
        "is_check": board.is_check(),
        "is_checkmate": board.is_checkmate(),
        "is_stalemate": board.is_stalemate(),
        "legal_move_count": board.legal_moves.count(),
        "first_legal_moves_san": legal_san,
        "material_points_excluding_kings": material,
        "pieces": pieces,
        "game_outcome": None if outcome is None else {
            "termination": outcome.termination.name,
            "winner": None if outcome.winner is None else ("white" if outcome.winner else "black")
        },
    }
    return board, facts


def numeric_matrix(board: chess.Board) -> str:
    rows = []
    for rank in range(7, -1, -1):
        row = []
        for file in range(8):
            piece = board.piece_at(chess.square(file, rank))
            if piece is None:
                row.append(0)
            else:
                value = PIECE_ID[piece.piece_type]
                row.append(value if piece.color else -value)
        rows.append(f"{rank + 1}: " + " ".join(f"{x:>2}" for x in row))
    return "Files a b c d e f g h; ranks are shown 8 to 1.\n" + "\n".join(rows)


def stockfish_summary(case: dict) -> dict | None:
    sf = case.get("stockfish") or {}
    if not sf.get("bestmove_san"):
        return None
    score = sf.get("score_white_pov") or {}
    pv = [item.get("san") for item in sf.get("pv_replay", []) if item.get("san")]
    return {"engine": sf.get("engine"), "depth": sf.get("depth"),
            "best_move_san": sf.get("bestmove_san"), "score_white_pov": score,
            "principal_variation_san": pv}


def make_user_input(case: dict, style: str, board: chess.Board, facts: dict) -> str:
    question = case["question"]
    if style == "fen_only":
        position = f"Position FEN: {case['fen']}\n"
    elif style == "numeric_matrix":
        position = (
            "Position en matrice numerique signee (positive=blanc, negative=noir).\n"
            "Codage: 1=pion, 2=cavalier, 3=fou, 4=tour, 5=dame, 6=roi; 0=vide.\n"
            f"Trait: {'blancs' if board.turn else 'noirs'}; droits de roque: {board.castling_xfen()}; "
            f"prise en passant: {board.ep_square and chess.square_name(board.ep_square) or '-'}; "
            f"demi-coup/numero de coup: {board.halfmove_clock}/{board.fullmove_number}.\n"
            f"{numeric_matrix(board)}\n"
        )
    elif style == "python_facts":
        position = "Faits calcules par python-chess depuis le FEN:\n" + json.dumps(
            facts, ensure_ascii=False, separators=(",", ":")) + "\n"
    elif style == "matrix_plus_facts":
        position = (
            "Matrice (positive=blanc, negative=noir; 1=pion, 2=cavalier, 3=fou, "
            "4=tour, 5=dame, 6=roi; 0=vide; rangs 8 vers 1, colonnes a vers h):\n"
            f"{numeric_matrix(board)}\nFaits python-chess:\n"
            + json.dumps(facts, ensure_ascii=False, separators=(",", ":"))
            + "\n"
        )
    else:
        raise ValueError(style)
    engine = stockfish_summary(case)
    shared_engine_evidence = (
        "Donnees Stockfish archivees pour exactement ce FEN (identiques dans tous les formats):\n"
        + json.dumps(engine, ensure_ascii=False, separators=(",", ":")) + "\n"
    )
    return position + shared_engine_evidence + "Question exacte: " + question


def append_jsonl(record: dict):
    with OUTPUT.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        stream.flush()


def main():
    if not SOURCE.is_file():
        raise FileNotFoundError(f"Saved Stockfish evidence not found: {SOURCE}")
    cases = load_cases()
    existing = set()
    if OUTPUT.exists():
        for line in OUTPUT.read_text(encoding="utf-8").splitlines():
            try:
                old = json.loads(line)
                existing.add((old["case_id"], old["input_style"], old["repeat"]))
            except (ValueError, KeyError):
                continue
    styles = ["fen_only", "numeric_matrix", "python_facts", "matrix_plus_facts"]
    status = {"model": MODEL, "ollama_endpoint": OLLAMA, "params": PARAMS,
              "repeats": REPEATS, "source_stockfish_json": str(SOURCE),
              "started_local": time.strftime("%Y-%m-%d %H:%M:%S"),
              "planned": len(cases) * len(styles) * REPEATS,
              "completed_before_run": len(existing)}
    SUMMARY.write_text(json.dumps(status, indent=2, ensure_ascii=False), encoding="utf-8")
    completed_this_run = 0
    for case in cases:
        board, facts = board_facts(case["fen"])
        for style in styles:
            user_input = make_user_input(case, style, board, facts)
            for repeat in range(1, REPEATS + 1):
                key = (case["id"], style, repeat)
                if key in existing:
                    continue
                seed = 20261127 + repeat
                payload = {"model": MODEL,
                           "messages": [{"role": "system", "content": SYSTEM},
                                        {"role": "user", "content": user_input}],
                           "stream": False,
                           "options": {**PARAMS, "seed": seed}}
                record = {"case_id": case["id"], "fen": case["fen"],
                          "question_exact": case["question"], "input_style": style,
                          "repeat": repeat, "request_id": f"{case['id']}__{style}__r{repeat}",
                          "raw_fen": case["fen"], "interpreted_python_facts": facts,
                          "raw_stockfish_record": case.get("stockfish"),
                          "system_prompt_exact": SYSTEM, "user_input_exact": user_input,
                          "provider": "Ollama local direct API", "model": MODEL,
                          "parameters": payload["options"], "request_payload": payload,
                          "started_epoch": time.time()}
                request = urllib.request.Request(
                    OLLAMA, data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"}, method="POST")
                try:
                    with urllib.request.urlopen(request, timeout=240) as response:
                        raw_response = response.read().decode("utf-8", errors="replace")
                    parsed = json.loads(raw_response)
                    record.update({"raw_http_response_json": parsed,
                                   "raw_llm_text": parsed.get("message", {}).get("content"),
                          "ollama_done_reason": parsed.get("done_reason"),
                                   "ollama_metrics": {key: parsed.get(key) for key in
                                     ("total_duration", "load_duration", "prompt_eval_count",
                                      "prompt_eval_duration", "eval_count", "eval_duration")}})
                except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
                    record["direct_call_error"] = repr(error)
                record["completed_epoch"] = time.time()
                append_jsonl(record)
                existing.add(key)
                completed_this_run += 1
                print(f"{completed_this_run}: {case['id']} | {style} | repeat {repeat} | "
                      f"{'OK' if 'raw_llm_text' in record else 'ERROR'}", flush=True)
    status.update({"completed_total": len(existing), "completed_this_run": completed_this_run,
                   "finished_local": time.strftime("%Y-%m-%d %H:%M:%S")})
    SUMMARY.write_text(json.dumps(status, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(status, ensure_ascii=False))


if __name__ == "__main__":
    main()
