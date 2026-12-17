"""Deterministic, question-scoped chess facts for external coaches."""
import re

import chess

from .chess_analysis import color_name, move_facts, move_line


def build_context(board, question, previous=None, last_move=None, analysis=None):
    """Build facts that can be verified from python-chess and cached engine data."""
    pieces = []
    attacked = []
    for square, piece in board.piece_map().items():
        name = chess.square_name(square)
        row = {"square": name, "piece": chess.piece_name(piece.piece_type), "color": color_name(piece.color)}
        pieces.append(row)
        if board.is_attacked_by(not piece.color, square):
            defended = board.is_attacked_by(piece.color, square)
            attacked.append({**row, "defended": defended,
                             "status": "attacked_and_defended" if defended else "attacked_undefended"})

    legal = list(board.legal_moves)
    candidates = []
    if analysis and isinstance(analysis, list):
        for result in analysis[:5]:
            try:
                line = move_line(board, [board.parse_uci(step["uci"]) for step in result.get("line", [])])
            except (KeyError, ValueError):
                continue
            if line:
                candidates.append({"line": line, "score": result.get("score"), "depth": result.get("depth")})

    forks = []
    pins = []
    discovered = []
    for move in legal:
        piece = board.piece_at(move.from_square)
        if piece is None:
            continue
        after = board.copy()
        after.push(move)
        targets = [chess.square_name(sq) for sq in after.attacks(move.to_square)
                   if after.piece_at(sq) and after.piece_at(sq).color != piece.color
                   and after.piece_at(sq).piece_type != chess.KING]
        if len(targets) >= 2:
            forks.append({"move": board.san(move), "targets": targets})
        if after.is_check() and move.from_square != move.to_square:
            # Record discovered checks only when a different friendly slider checks.
            checking = after.checkers()
            if any(sq != move.to_square for sq in checking):
                discovered.append({"move": board.san(move), "checkers": [chess.square_name(s) for s in checking]})
    for color in (chess.WHITE, chess.BLACK):
        for square, piece in board.piece_map().items():
            if piece.color == color and board.is_pinned(color, square):
                pins.append({"square": chess.square_name(square), "piece": chess.piece_name(piece.piece_type),
                             "color": color_name(color), "pinner_line": [chess.square_name(s) for s in board.pin(color, square)]})

    last_facts = []
    if previous is not None and last_move:
        try:
            last_facts = move_facts(previous, previous.parse_uci(last_move))
        except ValueError:
            last_facts = []
    requested = {"question": question, "mentions_threat": bool(re.search(r"menac|threat|danger", question, re.I)),
                 "mentions_tactic": bool(re.search(r"fourchette|clou|decouverte|fork|pin", question, re.I))}
    return {
        "facts": {"fen": board.fen(), "side_to_move": color_name(board.turn),
                  "legal_move_count": len(legal), "pieces": pieces, "attacked_pieces": attacked,
                  "immediate_forks": forks, "absolute_pins": pins, "discovered_checks": discovered,
                  "last_move": last_move, "last_move_facts": last_facts,
                  "previous_fen": previous.fen() if previous is not None else None,
                  "engine_candidates": candidates,
                  "deterministic_note": "Attacks are geometric facts; a tactical motif is not necessarily safe unless engine_lines confirms it."},
        "question_focus": requested,
    }
