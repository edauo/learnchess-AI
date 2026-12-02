import re

import chess

PIECES = ("", "pion", "cavalier", "fou", "tour", "dame", "roi")
VALUES = (0, 1, 3, 3, 5, 9, 0)


def color_name(color):
    return "Blancs" if color else "Noirs"


def position(fen, moves):
    board = chess.Board(fen)
    if not board.is_valid():
        raise ValueError("Cette position FEN est invalide.")
    for uci in moves:
        if board.is_game_over():
            raise ValueError("La partie est terminée.")
        push_legal_uci(board, uci)
    return board


def push_legal_uci(board, uci):
    move = board.parse_uci(uci)
    if not move:
        raise ValueError("Coup nul interdit.")
    board.push(move)


def move_line(board, moves):
    current = board.copy()
    line = []
    for move in moves:
        if move not in current.legal_moves:
            raise ValueError("Coup illégal dans la variante.")
        line.append({
            "san": current.san(move), "uci": move.uci(),
            "number": current.fullmove_number, "white": current.turn,
        })
        current.push(move)
    return line


def notation(line):
    return " ".join(
        f"{step['number']}{'.' if step['white'] else '…'} {step['san']}"
        for step in line
    )


def board_state(board):
    outcome = board.outcome()
    return {
        "fen": board.fen(), "start": board.root().fen(),
        "history": move_line(board.root(), board.move_stack),
        "pieces": {chess.square_name(sq): piece.symbol() for sq, piece in board.piece_map().items()},
        "legal": [] if outcome else [move.uci() for move in board.legal_moves],
        "white": board.turn, "check": chess.square_name(board.king(board.turn)) if board.is_check() else None,
        "outcome": outcome.termination.name if outcome else None,
        "winner": color_name(outcome.winner) if outcome and outcome.winner is not None else None,
    }


MOVE_PATTERN = re.compile(
    r"(?<![\w-])(?:[a-h][1-8][a-h][1-8][qrbn]?|(?:[O0]-[O0](?:-[O0])?)"
    r"|[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](?:=?[QRBN])?)[+#]?(?![\w-])"
)


def question_moves(text):
    return MOVE_PATTERN.findall(text)


def parse_line(board, tokens):
    current = board.copy()
    moves = []
    for token in tokens:
        try:
            if current.is_game_over():
                raise ValueError("Partie terminée")
            move = current.parse_san(token.replace("0", "O"))
        except ValueError as error:
            raise ValueError(f"Le coup {token} est illégal ou ambigu dans la position qui le précède.") from error
        moves.append(move)
        current.push(move)
    return moves


def material(board):
    return sum(VALUES[piece.piece_type] * (1 if piece.color else -1)
               for piece in board.piece_map().values())


def move_facts(board, move):
    san = board.san(move)
    piece = board.piece_at(move.from_square)
    victim = chess.PAWN if board.is_en_passant(move) else board.piece_type_at(move.to_square)
    castling = board.is_castling(move)
    square = chess.square_name(move.to_square)
    origin = chess.square_name(move.from_square)
    after = board.copy()
    after.push(move)
    facts = []
    if victim:
        facts.append(f"{san} capture une pièce ({PIECES[victim]}) en {square}."
                     if not board.is_en_passant(move) else f"{san} capture un pion en passant.")
    if castling:
        facts.append(f"{san} met le roi en {square} et déplace la tour.")
    if move.promotion:
        facts.append(f"{san} promeut le pion en {PIECES[move.promotion]}.")
    if after.is_checkmate():
        facts.append(f"{san} donne échec et mat.")
    elif after.is_check():
        facts.append(f"{san} donne échec.")
    if not castling:
        before_targets = board.attacks(move.from_square)
        after_targets = after.attacks(move.to_square)
        targets = []
        for target in after_targets - before_targets:
            enemy = after.piece_at(target)
            if enemy and enemy.color != piece.color and enemy.piece_type != chess.KING:
                targets.append(f"{PIECES[enemy.piece_type]} en {chess.square_name(target)}")
        if targets:
            facts.append(f"Après {san}, la pièce déplacée attaque " + ", ".join(targets) + ".")
        if piece.piece_type == chess.PAWN and not victim and not move.promotion:
            squares = ", ".join(chess.square_name(sq) for sq in after_targets)
            if squares:
                facts.append(f"{san} avance le pion de {origin} à {square}. Depuis {square}, ce pion contrôle {squares}.")
    return facts


def line_facts(board, moves):
    current = board.copy()
    facts = []
    for move in moves[:6]:
        facts.extend(move_facts(current, move))
        current.push(move)
    delta = material(current) - material(board)
    if delta:
        facts.append(f"Après les {min(len(moves), 6)} premiers demi-coups de cette ligne, "
                     f"le bilan matériel a évolué de {abs(delta)} point(s) en faveur des "
                     f"{color_name(delta > 0)} dans cette continuation.")
    return facts
