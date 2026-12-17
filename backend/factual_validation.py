"""Partial natural-language claim recognition backed by python-chess, not prose templates."""
import re

import chess

from .response_validator import (
    SelectionRejected, _move_states, _normalized, _piece_type, _MOVE_TOKEN,
    validate_discussion, validate_opening_examples, validate_position_answer,
)
from .chess_analysis import question_moves
from .fact_guard import plain, validate_facts


ENTITY = (r"(?P<piece>cavalier|knight|fou|bishop|tour|rook|dame|queen|roi|king|pion|pawn)"
          r"\s+(?:(?P<color>blanc(?:he)?|noire?|white|black)\s+)?(?:(?:en|sur|de|depuis|on|at)\s+)?(?P<origin>[a-h][1-8])")
PRESENCE = re.compile(r"\b" + ENTITY)
RELATION = re.compile(ENTITY + r"\s+(?P<negation>ne\s+)?"
                      r"(?P<verb>controler|attaquer|proteger|defendre|controle|surveille|attaque|vise|protege|defend|controls|attacks|defends)"
                      r"(?P<negative>\s+pas)?\s+(?P<targets>[^.!?;\n]+)")


def geometry(text, board, evidence, *, general):
    """Recognized relations must hold in a verified position, never in quoted history.

    General theoretical knight geometry needs no piece on the current board.
    Ambiguous/unrecognized prose remains outside this check's declared coverage.
    """
    text = plain(text)
    positions = [board]
    for before, move, _ in _move_states([r for r in evidence.values() if not r.get("hypothesis") and r.get("kind") != "played_history"]):
        positions.append(before)
        after = before.copy()
        after.push(move)
        positions.append(after)
    if not general:
        # Resolve an explicitly coloured unique piece when its square remains
        # unchanged throughout the verified lines (e.g. "le roi blanc contrôle").
        # Do not infer an identity for ambiguous or moving pieces.
        implicit = re.compile(r"\b(roi|dame|king|queen)\s+(blanc|noir|white|black)"
                              r"(?:\s+de|\s+peut(?:\s+maintenant)?)?"
                              r"(?=\s+(?:controler|attaquer|proteger|defendre|controle|surveille|attaque|vise|protege|defend|controls|attacks|defends)\b)")
        def locate(match):
            kind = _piece_type(match[1])
            color = match[2] in ("blanc", "white")
            squares = [list(position.pieces(kind, color)) for position in positions]
            if squares and all(len(s) == 1 and s == squares[0] for s in squares):
                return match[1] + " " + match[2] + " en " + chess.square_name(squares[0][0])
            return match[0]
        text = implicit.sub(locate, _normalized(text))
        for match in PRESENCE.finditer(_normalized(text)):
            # A conditional imagined placement is not asserted as a board fact.
            prefix = _normalized(text)[max(0, match.start() - 60):match.start()]
            if re.search(r"\b(?:si|imaginons|imagine|hypothese|if)\b[^.!?;]*$", prefix):
                continue
            origin = chess.parse_square(match["origin"])
            color = None if match["color"] is None else match["color"].startswith(("blanc", "white"))
            if not any((piece := position.piece_at(origin)) is not None
                       and piece.piece_type == _piece_type(match["piece"])
                       and (color is None or piece.color == color) for position in positions):
                error = SelectionRejected("conversation_piece_position_contradicted")
                error.fragment = match[0]
                actual = board.piece_at(origin)
                error.details = {"fen": board.fen(), "square": match["origin"],
                                 "piece_actuelle": actual.symbol() if actual else None}
                raise error
    for match in RELATION.finditer(_normalized(text)):
        origin = chess.parse_square(match["origin"])
        kind = _piece_type(match["piece"])
        # Check only the explicit grammatical object, not squares in a later
        # strategic explanation ("f5, ce qui rend e4 plus facile à contester").
        target_list = re.match(
            r"(?:(?:le|la|les|un|une|the|a)\s+)?"
            r"(?:(?:cases?|squares?)\s+)?"
            r"(?:(?:pion|cavalier|fou|tour|dame|roi|pawn|knight|bishop|rook|queen|king)\s+)?"
            r"(?:(?:en|sur|de|depuis|on|at)\s+)?"
            r"([a-h][1-8](?:(?:\s*,\s*|\s+(?:et|and)\s+)[a-h][1-8])*)",
            match["targets"],
        )
        targets = re.findall(r"\b[a-h][1-8]\b", target_list[1]) if target_list else []
        candidates = positions
        if general:
            # No occupancy/blocker assertions for theoretical sliders without a diagram.
            if kind != chess.KNIGHT:
                continue
            empty = chess.Board.empty()
            empty.set_piece_at(origin, chess.Piece(kind, chess.WHITE))
            candidates = [empty]
        color = None if match["color"] is None else match["color"].startswith(("blanc", "white"))
        for name in targets:
            target = chess.parse_square(name)
            expected = not bool(match["negation"] and match["negative"])
            supported = False
            for position in candidates:
                piece = position.piece_at(origin)
                if piece is None or piece.piece_type != kind or (color is not None and piece.color != color):
                    continue
                actual = target in position.attacks(origin)
                victim = position.piece_at(target)
                if match["verb"] in ("protege", "proteger", "defend", "defendre", "defends"):
                    actual = actual and victim is not None and piece.color == victim.color
                if actual == expected:
                    supported = True
                    break
            if not supported:
                error = SelectionRejected("conversation_geometry_contradicted")
                error.fragment = match[0][:480]
                error.details = {"fen": board.fen(), "origin": match["origin"], "target": name,
                                 "cases_attaquees_position_courante": [chess.square_name(sq) for sq in board.attacks(origin)]}
                raise error


def validate_conversation(text, evidence, board, *, guided, general):
    original = text.get("answer") if isinstance(text, dict) else text
    checked = original
    if isinstance(original, str):
        if not guided:
            validate_facts(original, board, evidence, general=general)
        # A legal-move checker must also accept a *true statement of illegality*.
        illegal = re.compile(r"(?P<move>" + _MOVE_TOKEN.pattern + r")\s+"
                             r"(?:(?:est|serait|is)\s+(?:illegal|illégal)|n[’']est pas l[eé]gal)", re.I)
        for match in reversed(list(illegal.finditer(original))) if not guided else ():
            token = match["move"].translate(str.maketrans("CFTD", "NBRQ"))
            try:
                board.parse_san(token)
            except ValueError:
                checked = checked[:match.start()] + "Ce coup est illégal" + checked[match.end():]
            else:
                error = SelectionRejected("conversation_false_illegality")
                error.fragment = match[0]
                raise error
        # Documents may contain legal examples that are not the actual game.
        for match in re.finditer(r"(?:coups que tu montres|coups jou[eé]s|played moves).{0,15}"
                                 r"\(([^)]+)\)", original, re.I):
            tokens = question_moves(match[1])
            replay = board.root()
            claimed = []
            try:
                for token in tokens:
                    move = replay.parse_san(token)
                    claimed.append(move)
                    replay.push(move)
            except ValueError:
                claimed = [None]
            if claimed and claimed != board.move_stack[:len(claimed)]:
                error = SelectionRejected("conversation_played_history_mismatch")
                error.fragment = match[0][:480]
                raise error
    if general and not guided:
        _, answer = validate_discussion(checked)
        validate_opening_examples(answer)
    else:
        answer = validate_position_answer(checked, evidence, guided=guided, position_fen=board.fen())
    if not guided:
        geometry(answer, board, evidence, general=general)
    # Preserve authored wording after checking the special illegal-move assertion.
    return original if checked != original and "[[" not in original else answer
