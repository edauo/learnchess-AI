import chess

from .chess_analysis import VALUES, color_name, material, move_line
from .response_validator import validated_line
from .stockfish_service import EngineUnavailable

# Ordered by increasing loss. A brilliant move uses the same palette contract.
CATEGORIES = (
    ("excellent", "Excellent coup", "!", "#2ECC71", 1),
    ("very_good", "Très bon coup", "★", "#7CB342", 0.5),
    ("good", "Bon coup", "✓", "#3498DB", 0.2),
    ("correct", "Coup correct", "=", "#95A5A6", 0),
    ("inaccuracy", "Imprécision", "?!", "#F1C40F", -0.5),
    ("mistake", "Erreur", "?", "#E67E22", -1),
    ("blunder", "Gaffe", "??", "#E74C3C", -2),
)
BRILLIANT = ("brilliant", "Brillant", "!!", "#1ABC9C", 2)
LIMITS = (10, 25, 50, 75, 125, 200)


def settings(depth, limits):
    maximum = int(depth)
    thresholds = tuple(int(value) for value in limits.split(",")) if limits else LIMITS
    if (not 1 <= maximum <= 22 or len(thresholds) != 6 or thresholds[0] < 0
            or any(after <= before for before, after in zip(thresholds, thresholds[1:]))):
        raise ValueError("Vérifiez MOVE_ANNOTATION_DEPTH et MOVE_ANNOTATION_THRESHOLDS dans .env.")
    return maximum, thresholds


def classify(loss, thresholds=LIMITS, *, brilliant=False):
    if brilliant:
        return BRILLIANT
    return next((category for maximum, category in zip(thresholds, CATEGORIES) if loss <= maximum),
                CATEGORIES[-1])


def mate_category(best, played, mover, same_move):
    own = color_name(mover)
    best_win, played_win = best["winner"], played["winner"]
    if same_move:
        return CATEGORIES[0], "Le coup correspond au premier choix de Stockfish dans une ligne de mat."
    if played_win == own and best_win != own:
        return CATEGORIES[0], "Le coup conserve ou réalise un mat pour le camp qui joue."
    if best_win == own and played_win != own:
        return CATEGORIES[-1], "Le mat annoncé dans la meilleure continuation n’est plus confirmé après ce coup."
    if played_win is not None and played_win != own and best_win is None:
        return CATEGORIES[-1], "Stockfish annonce un mat adverse après ce coup."
    if best_win is not None and best_win == played_win:
        before, after = abs(best["mate"]), abs(played["mate"])
        improves = after <= before if played_win == own else after >= before
        return (CATEGORIES[0] if improves else CATEGORIES[3 if played_win == own else 5],
                "Comparaison des distances de mat depuis la même position de départ.")
    return CATEGORIES[0], "La recherche après ce coup n’annonce plus le mat adverse de la référence."


def confirmed_sacrifice(board, move, line, best, played, loss):
    if (loss is None or loss > 10 or move != best or played["cp"] is None
            or played["cp"] * (1 if board.turn else -1) <= 0 or board.is_check()
            or board.legal_moves.count() <= 1 or board.is_capture(move) or move.promotion
            or board.is_castling(move) or board.gives_check(move) or len(line) < 5):
        return False
    piece = board.piece_type_at(move.from_square)
    if piece not in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
        return False
    after = board.copy()
    after.push(move)
    reply = line[1]
    if after.legal_moves.count() <= 1 or reply.to_square != move.to_square or not after.is_capture(reply):
        return False
    if board.is_attacked_by(not board.turn, move.from_square):
        return False
    for step in line[1:5]:
        after.push(step)
    return (material(board) - material(after)) * (1 if board.turn else -1) >= VALUES[piece] - 1


async def annotate(engine, board, move, *, depth, thresholds):
    best = await engine.analyse_for_annotation(board, depth=depth)
    best_moves = validated_line(board, best)
    if not best_moves:
        raise EngineUnavailable("Stockfish n’a fourni aucun coup de référence.")
    same_move = move == best_moves[0]
    played = best if same_move else await engine.analyse_for_annotation(board, depth=depth, roots=[move])
    played_moves = validated_line(board, played)
    if not played_moves or played_moves[0] != move:
        raise EngineUnavailable("Stockfish n’a pas confirmé le coup joué.")

    after = board.copy()
    after.push(move)
    best_score, played_score = best["score"], played["score"]
    loss = None
    if after.is_checkmate():
        category, explanation = CATEGORIES[0], "Le coup donne échec et mat."
    elif best_score["cp"] is None or played_score["cp"] is None:
        category, explanation = mate_category(best_score, played_score, board.turn, same_move)
    else:
        difference = (best_score["cp"] - played_score["cp"]) * (1 if board.turn else -1)
        loss = max(0, difference)
        brilliant = confirmed_sacrifice(board, move, played_moves, best_moves[0], played_score, loss)
        category = classify(loss, thresholds, brilliant=brilliant)
        if brilliant:
            explanation = "Stockfish accepte le sacrifice dans sa ligne, et le camp qui joue garde l’avantage malgré la perte de matériel."
        elif board.legal_moves.count() == 1:
            explanation = "Il s’agissait du seul coup légal."
        else:
            explanation = "Comparaison Stockfish à profondeur " + str(depth) + "."
    kind, label, symbol, color, score = category
    return {"kind": kind, "label": label, "symbol": symbol, "color": color,
            "cpl": loss, "score": score, "depth": depth,
            "fen_before": board.fen(), "fen_after": after.fen(),
            "move": move_line(board, [move])[0], "explanation": explanation}
