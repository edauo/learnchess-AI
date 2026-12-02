import chess

from .chess_analysis import PIECES, color_name, move_facts, notation
from .response_validator import validated_line


def tactical_effect(board, move):
    san = board.san(move)
    before = board.copy()
    victim = before.piece_at(move.to_square)
    before.push(move)
    if before.is_checkmate():
        return f"{san} donne échec et mat."
    if board.is_en_passant(move):
        return f"{san} prend un pion en passant."
    if victim:
        text = f"{san} prend une pièce ({PIECES[victim.piece_type]}) en {chess.square_name(move.to_square)}."
        attacks = before.attacks(move.to_square)
        new_targets = [chess.square_name(sq) for sq in attacks - board.attacks(move.from_square)
                       if before.piece_type_at(sq) in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN)
                       and before.color_at(sq) == before.turn]
        if new_targets:
            text += f" La pièce qui prend attaque aussi {' et '.join(new_targets)}, créant une seconde cible."
        return text
    if before.is_check():
        return f"{san} donne échec et oblige le camp au trait à y répondre."
    return ""


def isolated_pawns(board, side):
    pawns = board.pieces(chess.PAWN, side)
    files = {chess.square_file(square) for square in pawns}
    return [chess.square_name(square) for square in pawns
            if not {chess.square_file(square) - 1, chess.square_file(square) + 1} & files]


def weakness(board, side):
    camp = color_name(side)
    own = board.pieces(chess.PAWN, side)
    attacked = sorted(square for square in own if board.is_attacked_by(not side, square)
                      and not board.is_attacked_by(side, square))
    facts = []
    if attacked:
        square = attacked[0]
        attackers = ", ".join(chess.square_name(sq) for sq in board.attackers(not side, square))
        facts.append(f"Le pion {chess.square_name(square)} des {camp} est sans défense directe et attaqué depuis {attackers}. "
                     "C’est une cible à surveiller. La possibilité d’une prise dépend du trait et des réponses.")
    isolated = isolated_pawns(board, side)
    if isolated:
        facts.append(f"Les {camp} ont des pions isolés en {', '.join(isolated)}. Aucun pion ami d’une colonne voisine "
                     "ne peut les soutenir. Leur exploitabilité reste à vérifier.")
    return facts or [f"Le contrôle des pions des {camp} ne révèle ni pion isolé ni pion attaqué sans défense directe. "
                     "Ce contrôle limité ne suffit pas à exclure une faiblesse tactique."]


def plan(board, side):
    camp = color_name(side)
    opponent = color_name(not side)
    enemy_center = chess.SquareSet([chess.D4, chess.E4, chess.D5, chess.E5]) & board.pieces(chess.PAWN, not side)
    for square in enemy_center:
        pawns = board.attackers(side, square) & board.pieces(chess.PAWN, side)
        if pawns:
            origin = chess.square_name(min(pawns))
            target = chess.square_name(square)
            return [f"Pour les {camp}, je conseillerais d’abord de maintenir la pression sur le centre. "
                    f"Le pion {origin} attaque le pion {target} des {opponent}. "
                    "Avant d’échanger, vérifiez si la réponse adverse maintient la pression ou libère ses pièces."]
    if isolated_pawns(board, not side):
        target = isolated_pawns(board, not side)[0]
        return [f"Pour les {camp}, un plan à examiner est de contrôler la case d’avance du pion isolé {target}. "
                "S’il peut être bloqué durablement, cherchez une pièce capable d’accroître la pression."]
    return [f"Pour les {camp}, je n’ai pas établi de cible centrale immédiate à partir des pions. "
            "Comparez l’activité des pièces avant de choisir un plan plus précis."]


def short_line(analysis, detail, *, count=4):
    return notation(analysis["line"][:count * (2 if detail else 1)])


def candidate_effect(board, analysis, *, reply_only=False):
    moves = validated_line(board, analysis)
    current = board.copy()
    if reply_only and moves:
        current.push(moves.pop(0))
    if not moves:
        return []
    effect = tactical_effect(current, moves[0])
    return [effect] if effect else move_facts(current, moves[0])
