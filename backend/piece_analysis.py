import re

import chess

from .chess_analysis import PIECES, color_name

ACTIVITY = re.compile(r"passi(?:f|ve)|ne sert a rien|ameliorer|inactive|bloque|blocked|mobilite|activity|improve")
BISHOP = re.compile(r"\b(?:fous?|bishops?)\b")
KNIGHT = re.compile(r"\b(?:cavaliers?|knights?)\b")
COMPARE = re.compile(r"meilleur|superieur|compare|better|worse|moins bon")
BOARD = re.compile(r"\b(?:mon|ma|mes|son|sa|my|his|her|cette|this|ici|here)\b")


def activity_topics(text):
    if BISHOP.search(text) and KNIGHT.search(text) and COMPARE.search(text):
        return ("minor_piece_comparison", "piece_activity", "pawn_breaks")
    if ACTIVITY.search(text) and (BISHOP.search(text) or KNIGHT.search(text) or "piece" in text):
        if re.search(r"bloqu|blocked", text) and BISHOP.search(text):
            return ("piece_activity", "pawn_breaks", "piece_maneuvering")
        return ("piece_activity", "piece_maneuvering", "minor_piece_comparison") if not KNIGHT.search(text) else (
            "piece_activity", "outposts", "piece_maneuvering")
    return ()


def position_activity(text):
    return bool(BOARD.search(text) and activity_topics(text))


def piece_evidence(board, text):
    player = board.turn
    if re.search(r"\b(?:blancs?|white)\b", text) and not re.search(r"\b(?:noirs?|black)\b", text):
        player = chess.WHITE
    elif re.search(r"\b(?:noirs?|black)\b", text) and not re.search(r"\b(?:blancs?|white)\b", text):
        player = chess.BLACK
    compare = BISHOP.search(text) and KNIGHT.search(text) and COMPARE.search(text)
    own_kind = chess.KNIGHT if KNIGHT.search(text) and (
        not BISHOP.search(text) or KNIGHT.search(text).start() < BISHOP.search(text).start()
    ) else chess.BISHOP
    squares = re.findall(r"\b[a-h][1-8]\b", text)
    if not (BISHOP.search(text) or KNIGHT.search(text)):
        square = chess.parse_square(squares[0]) if squares else None
        piece = board.piece_at(square) if square is not None else None
        if piece is None:
            return [], "Indiquez la pièce ou sa case, par exemple le fou en c1."
        own_kind, player = piece.piece_type, piece.color
    targets = [(player, own_kind)]
    if compare:
        targets.append((not player, chess.BISHOP if own_kind == chess.KNIGHT else chess.KNIGHT))
    facts = []
    for index, (color, kind) in enumerate(targets):
        choices = board.pieces(kind, color)
        if index < len(squares):
            choices &= chess.SquareSet([chess.parse_square(squares[index])])
        if not choices:
            return [], f"Aucun {PIECES[kind]} des {color_name(color)} ne correspond à la demande."
        for square in choices:
            name = f"{PIECES[kind]} {chess.square_name(square)} ({color_name(color)})"
            destinations = board.attacks(square) - chess.SquareSet(board.occupied_co[color])
            attacked = sum(board.is_attacked_by(not color, dst) for dst in destinations)
            facts.append(f"{name} : {len(destinations)} destination(s) géométrique(s), "
                         f"dont {attacked} attaquée(s) par l’autre camp.")
            if kind == chess.BISHOP:
                blockers = board.attacks(square) & board.pieces(chess.PAWN, color)
                if blockers:
                    facts.append(f"Des pions amis en {', '.join(chess.square_name(sq) for sq in blockers)} "
                                 f"ferment des diagonales du {name}.")
                    if color == board.turn and not board.is_game_over():
                        for move in board.legal_moves:
                            if move.from_square not in blockers or board.is_capture(move):
                                continue
                            after = board.copy(stack=False)
                            after.push(move)
                            opened = (after.attacks(square) - chess.SquareSet(after.occupied_co[color])) - destinations
                            if opened:
                                facts.append(f"La poussée légale {board.san(move)} libère "
                                             f"{', '.join(chess.square_name(dst) for dst in opened)} pour le {name}. "
                                             "Vérifiez la réponse adverse avant de choisir ce coup.")
                                break
            if color == board.turn and not board.is_game_over():
                legal = [board.san(move) for move in board.legal_moves if move.from_square == square]
                facts.append(f"Coups légaux du {name} : {', '.join(legal) if legal else 'aucun'}.")
    if compare:
        center = chess.SquareSet([chess.D4, chess.E4, chess.D5, chess.E5])
        white = len(board.pieces(chess.PAWN, chess.WHITE) & center)
        black = len(board.pieces(chess.PAWN, chess.BLACK) & center)
        blocked = [chess.square_name(square) for square in center
                   if board.piece_type_at(square) == chess.PAWN
                   and board.piece_at(square + (8 if board.color_at(square) else -8))]
        facts.append(f"Dans le centre, {white} pion(s) blanc(s) et {black} pion(s) noir(s) occupent les quatre cases centrales.")
        if blocked:
            facts.append(f"Avance directe obstruée pour les pions centraux en {', '.join(blocked)}. "
                         "Une capture ou une rupture latérale peut encore modifier la structure.")
    return facts, ""
