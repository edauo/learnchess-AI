import re

import chess

from .chess_analysis import PIECES, color_name, material, move_line, notation, question_moves
from .coach_intent import ALTERNATIVE, PLAN, WEAKNESS
from .dialogue import topic


CURRENT = re.compile(
    r"cette position|position actuelle|cet echiquier|sur l.echiquier|\bici\b|ce coup|mon (?:roi|coup|adversaire)"
    r"|ma (?:position|variante|partie)|this (?:position|board|move)|current (?:position|board)"
    r"|\bhere\b|my (?:king|move|opponent|position|line)"
)
RULE_QUESTION = re.compile(
    r"comment (?:fonctionne|marche|se deplace|jouer)|qu.est.ce qu|que signifie|c.est quoi|"
    r"what (?:is|are|does) |how (?:does|do|to) |difference entre|difference between"
)
GENERAL_TOPIC = re.compile(
    r"en passant|roque|castl|\bpat\b|stalemate|promotion|fourchette|fork|clouage|pin\b|"
    r"enfilade|skewer|ouverture|opening|defense|gambit|sicilien|sicilian|london|"
    r"notation|regel|regle|rating|elo\b|zugzwang|opposition|finale|endgame|"
    r"strategie|strategy|tactique|tactic|controle du centre|developpement|checkmate|echec et mat"
)
BOARD_QUESTION = re.compile(
    r"qui a le trait|a qui (?:est )?le trait|whose turn|who (?:moves|is to move)|"
    r"(?:mon roi|je suis|on est|suis.je|est.il|qui est|roi (?:blanc|noir)).{0,24}en echec|"
    r"(?:am i|is (?:my|the) (?:white |black )?king).{0,24}in check|"
    r"coups (?:sont )?(?:legaux|possibles)|legal moves|"
    r"puis.je (?:roquer|jouer|prendre)|est.ce que je peux (?:roquer|jouer|prendre)|"
    r"can i (?:castle|play|take|capture)|is .{1,14} legal|est.il legal|"
    r"(?:quelles? (?:sont les )?prises|quelles? pieces? puis.je prendre|captures? (?:are )?available|what can i capture)|"
    r"quelle piece.{0,18}(?:sur|en) |what piece.{0,18} on |"
    r"bilan materiel|avantage materiel|material (?:balance|advantage)|"
    r"(?:mon|ma|my) (?:cavalier|fou|tour|dame|roi|pion|knight|bishop|rook|queen|king|pawn).{0,35}(?:attaque|attacked)|"
    r"mat en (?:1|un)\b|mate in (?:1|one)\b|(?:est.ce|est.on|suis.je).{0,18}(?:mat|pat)\b"
)
ENGINE_QUESTION = re.compile(
    r"meilleur(?:e)? (?:coup|sequence|variante|continuation|reponse)|best (?:move|line|sequence|continuation|reply)|"
    r"dernier coup|last move|coup joue|mon erreur|my mistake|"
    r"que (?:menac(?:e|ent)|risque|jouer|devrais.je jouer)|menace.{0,30}(?:adversaire|ici|blancs|noirs)|"
    r"what (?:does my opponent threaten|should i play|is the threat)|"
    r"evalue|evaluate|evaluation|avantage|who (?:is winning|has the advantage)|"
    r"qui (?:gagne|a l.avantage)|analyse (?:la|cette|ma) position|analy[sz]e (?:this|the|my) position|"
    r"(?:quel plan|comment jouer|what plan|how should i play).{0,45}(?:ici|cette position|here|this position)|"
    r"cette variante|ma variante|sequence proposee|"
    r"^(?:donne.moi|montre.moi|give me) (?:un (?:autre )?indice|la (?:solution|reponse)|a hint|the (?:answer|solution))[ ?!.]*$"
)
OPENING_DISCUSSION = re.compile(
    r"\b(?:ouverture|opening|sicilien\w*|sicilian|gambit|london|ruy lopez|caro.kann)\b"
)
GENERAL_ANSWERS = (
    (r"en passant", "Un pion peut prendre en passant lorsqu’un pion adverse avance de deux cases depuis sa case de départ et arrive à côté de lui. La prise se joue immédiatement, sur la case que le pion adverse a traversée."),
    (r"roque|castl", "Le roi se déplace de deux cases vers une tour, puis la tour se place de l’autre côté du roi. Le roi et cette tour doivent n’avoir jamais bougé, les cases entre eux doivent être libres, et le roi ne peut ni être en échec, ni traverser ou atteindre une case attaquée."),
    (r"\bpat\b|stalemate", "Le pat survient lorsque le joueur au trait n’a aucun coup légal et que son roi n’est pas en échec. La partie est nulle. Si le roi est en échec dans la même situation, c’est un mat."),
    (r"fourchette|fork", "Une fourchette est une attaque simultanée de deux cibles par une même pièce. Par exemple, un cavalier peut donner échec tout en attaquant une tour."),
    (r"clouage|pin\b", "Un clouage immobilise ou décourage le déplacement d’une pièce qui protège une cible derrière elle. Si cette cible est le roi, la pièce ne peut pas jouer un coup qui expose le roi à l’échec."),
    (r"promotion", "Quand un pion atteint la dernière rangée, il est promu immédiatement en dame, tour, fou ou cavalier de sa couleur."),
    (r"echec et mat|checkmate", "Le roi est mat lorsqu’il est en échec et que le camp au trait n’a aucun coup légal pour en sortir."),
    (r"defense sicilienne", "La défense sicilienne commence par 1. e4 c5. Le pion noir contrôle d4 et crée une structure asymétrique, ce qui offre aux Noirs des possibilités de contre-jeu."),
)


def scope(question, text):
    if re.search(r"(?:^|\s)[prnbqkPRNBQK1-8/]+(?:/[prnbqkPRNBQK1-8]+){7}\s+[wb]\b", question):
        return "external_position"
    if RULE_QUESTION.search(text) and GENERAL_TOPIC.search(text) and not CURRENT.search(text):
        if not BOARD_QUESTION.search(text) or OPENING_DISCUSSION.search(text):
            return "general"
    if (OPENING_DISCUSSION.search(text) or re.search(r"populaire|popular|aux echecs|in chess", text)) and not (
            CURRENT.search(text) or BOARD_QUESTION.search(text)):
        return "general"
    if BOARD_QUESTION.search(text):
        return "board"
    if topic(text) == "center_control" and re.search(r"\b(?:controle|controler|control|dominer|dominate)\b", text):
        return "position" if CURRENT.search(text) else "general"
    if (ENGINE_QUESTION.search(text) or question_moves(question) or ALTERNATIVE.search(text)
            or ((PLAN.search(text) or WEAKNESS.search(text)) and (
                CURRENT.search(text) or re.search(r"\b(?:blancs|noirs|white|black)\b", text)))):
        return "engine"
    if CURRENT.search(text):
        return "position"
    return "general"


def local_knowledge(text):
    if re.fullmatch(r"what is (?:the )?sicilian (?:defense|defence)(?: in chess)?[ ?!.]*", text):
        return "The Sicilian Defense begins with 1. e4 c5. Black controls d4 with the c-pawn and creates an asymmetrical position with chances for counterplay."
    comparison = text.replace("echec et mat", "checkmate")
    if RULE_QUESTION.match(text) and len(text.split()) <= 9 and not re.search(
            r"\b(?:et|exemple|compare|difference|versus|why|pourquoi|when|quand)\b", comparison):
        for pattern, answer in GENERAL_ANSWERS:
            if re.search(pattern, text):
                return answer
    return None


def board_answer(board, question, text):
    turn = color_name(board.turn)
    legal = list(board.legal_moves) if not board.is_game_over() else []
    if re.search(r"a le trait|le trait|whose turn|who (?:moves|is to move)", text):
        return f"Les {turn} ont le trait."
    if re.search(r"mat en (?:1|un)\b|mate in (?:1|one)\b", text):
        mates = []
        for move in legal:
            san = board.san(move)
            board.push(move)
            try:
                if board.is_checkmate():
                    mates.append(san)
            finally:
                board.pop()
        return "Mat en un · " + ", ".join(mates) + "." if mates else "Aucun mat en un pour le camp au trait."
    if re.search(r"est.ce|est.on|suis.je", text) and re.search(r"\b(?:mat|pat)\b", text):
        if board.is_checkmate():
            return f"Les {turn} sont échec et mat."
        if board.is_stalemate():
            return f"Les {turn} sont pat."
        return "La position affichée n’est ni un mat ni un pat."
    if re.search(r"en echec|in check", text):
        color = chess.WHITE if re.search(r"roi blanc|white king", text) else (
            chess.BLACK if re.search(r"roi noir|black king", text) else board.turn
        )
        checked = board.is_attacked_by(not color, board.king(color))
        return f"Le roi des {color_name(color)} est {'en échec' if checked else 'hors échec'}."
    if re.search(r"materiel|material", text):
        balance = material(board)
        return (f"Les {color_name(balance > 0)} ont {abs(balance)} point(s) de matériel de plus "
                "selon le barème usuel 1–3–3–5–9." if balance else "Le bilan matériel est équilibré selon le barème usuel 1–3–3–5–9.")
    if re.search(r"attaque|attacked", text):
        piece_names = ("", "pawn", "knight", "bishop", "rook", "queen", "king")
        piece_type = next((kind for kind in chess.PIECE_TYPES if re.search(
            rf"\b(?:{PIECES[kind]}|{piece_names[kind]})\b", text)), None)
        if piece_type is not None:
            squares = board.pieces(piece_type, board.turn)
            named = [chess.parse_square(token) for token in question_moves(question) if re.fullmatch(r"[a-h][1-8]", token)]
            if named:
                squares = squares & chess.SquareSet(named)
            if not squares:
                return f"Aucune pièce de ce type pour les {turn} sur les cases demandées."
            return f"Pour les {turn} au trait : " + "; ".join(
                f"{chess.square_name(square)} {'est attaquée' if board.is_attacked_by(not board.turn, square) else 'est hors attaque'}"
                for square in squares
            ) + ". Une attaque ne garantit pas une prise légale ni un gain de matériel."
    if re.search(r"prises|pieces? puis.je prendre|captures? (?:are )?available|what can i capture", text):
        captures = [move for move in legal if board.is_capture(move)]
        return ("Prises légales · " + notation_for_moves(board, captures) if captures
                else "Aucune prise légale pour le camp au trait.")
    if re.search(r"roquer|castle", text):
        legal = [move for move in legal if board.is_castling(move)]
        return "Roques légaux · " + notation_for_moves(board, legal) if legal else f"Les {turn} ne peuvent pas roquer dans cette position."
    tokens = question_moves(question)
    if re.search(r"quelle piece|what piece", text) and tokens and re.fullmatch(r"[a-h][1-8]", tokens[-1]):
        square = tokens[-1]
        piece = board.piece_at(chess.parse_square(square))
        return (f"En {square}, il y a une pièce des {color_name(piece.color)} ({PIECES[piece.piece_type]})."
                if piece else f"La case {square} est vide.")
    if tokens:
        try:
            move = board.parse_san(tokens[0].replace("0", "O"))
        except ValueError:
            return f"{tokens[0]} est illégal ou ambigu dans la position affichée."
        if move in legal:
            return f"{board.san(move)} est légal pour les {turn} dans cette position."
        return f"{tokens[0]} ne peut pas être joué dans la position affichée."
    if re.search(r"legaux|possibles|legal moves", text):
        return "Coups légaux · " + notation_for_moves(board, legal) if legal else "Aucun coup jouable dans cette position."
    return "Indiquez le coup ou la case que vous voulez vérifier dans la position affichée."


def notation_for_moves(board, moves):
    return ", ".join(notation(move_line(board, [move])) for move in moves) + "."
