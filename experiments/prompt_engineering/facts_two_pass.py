"""Deterministic facts available to E, derived only from the frozen fixtures."""
import chess

from backend.chess_analysis import color_name, move_line
from backend.coach_orchestrator import normalize_san


def scenario_board(scenario):
    board = chess.Board()
    for san in scenario["setup"]:
        board.push_san(san)
    if board.fen() != scenario["fen"]:
        raise ValueError("scenario_fen_mismatch")
    return board


def catalog(scenario):
    if scenario["general"] or scenario["mode"] == "guided":
        return {}
    board = scenario_board(scenario)
    facts = {}
    facts["board"] = {
        "type": "position", "fen": board.fen(), "trait": color_name(board.turn),
        "pieces": {chess.square_name(square): piece.symbol() for square, piece in board.piece_map().items()},
        "legend": "P pion, N cavalier, B fou, R tour, Q dame, K roi. Majuscules Blancs.",
        "check": board.is_check(),
    }
    for san in scenario["candidates"]:
        move = board.parse_san(normalize_san(san))
        after = board.copy()
        piece = board.piece_at(move.from_square)
        capture = board.is_capture(move)
        victim = chess.PAWN if board.is_en_passant(move) else board.piece_type_at(move.to_square)
        after.push(move)
        facts["candidate:"+san] = {
            "type": "consequence", "move": board.san(move), "uci": move.uci(), "fen_after": after.fen(),
            "piece": piece.symbol(), "from": chess.square_name(move.from_square), "to": chess.square_name(move.to_square),
            "geometric_attacks_after": [chess.square_name(square) for square in sorted(after.attacks(move.to_square))],
            "capture": capture, "victim_type": chess.piece_name(victim) if victim else None,
            "check": after.is_check(), "checkmate": after.is_checkmate(),
            "castling": board.is_castling(move),
        }
    for key, row in scenario["evidence"].items():
        facts["engine:"+key] = {"type": "engine", **row}
    return facts


def augmented_evidence(scenario):
    evidence = dict(scenario["evidence"])
    if scenario["general"]:
        return evidence
    board = scenario_board(scenario)
    evidence["history"] = {"kind": "played_history", "fen": board.root().fen(),
                           "line": move_line(board.root(), board.move_stack), "events": []}
    return evidence
