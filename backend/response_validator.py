import re
import unicodedata

import chess

from .chess_analysis import MOVE_PATTERN, move_line, parse_line, question_moves


# Payload bound prevents pathological responses from exhausting memory.
MAX_RESPONSE_CHARACTERS = 32768


class SelectionRejected(ValueError):
    def __init__(self, rule):
        self.rule = rule
        self.fragment = ""
        super().__init__(rule)


def validated_line(board, analysis):
    moves = [chess.Move.from_uci(step["uci"]) for step in analysis["line"]]
    if move_line(board, moves) != analysis["line"]:
        raise ValueError("Notation Stockfish incohérente.")
    return moves


def validate_discussion(data):
    if isinstance(data, str):
        data = {"kind": "general", "answer": data}
    if not isinstance(data, dict) or "answer" not in data:
        raise SelectionRejected("discussion_exact_keys")
    kind, answer = data.get("kind", "general"), data["answer"]
    if kind not in ("general", "position", "outside", "clarify") or not isinstance(answer, str):
        raise SelectionRejected("discussion_fields")
    if kind != "general":
        if not answer:
            return kind, ""
    if not 1 <= len(answer.strip()) <= MAX_RESPONSE_CHARACTERS:
        raise SelectionRejected("discussion_answer_length")
    normalized = "".join(c for c in unicodedata.normalize("NFD", answer.lower()) if not unicodedata.combining(c))
    if re.search(r"(?:capturer|prendre)(?: ou deplacer)? (?:son|le|un) roi\b|\b(?:capture|take) (?:the|a|your) king\b",
                 normalized) and not re.search(r"(?:ne peut pas|interdit|illegal|cannot|never|not allowed)", normalized):
        raise SelectionRejected("illegal_king_capture_claim")
    if re.search(
            r"stockfish (?:confirme|donne|evalue|recommande|shows|confirms|recommends|evaluates)|"
            r"(?:evaluation|score|eval)\s*(?::|=|is|est)\s*[+-]?\d",
            normalized):
        raise SelectionRejected("discussion_ungrounded_position_claim")
    jumping_piece = r"(?:fous?|tours?|dames?|rois?|pions?|bishops?|rooks?|queens?|kings?|pawns?)"
    for phrase in re.split(r"[.!?;]", normalized):
        if re.search(rf"\b{jumping_piece}\b.{{0,30}}\b(?:peu(?:t|vent)|capables? de|can)\s+"
                     r"(?:sauter|jump|leap)\s+(?:par.dessus|over)\b", phrase):
            raise SelectionRejected("illegal_piece_jump_claim")
    return kind, answer


def validate_opening_examples(answer):
    # A numbered line starting at move 1 denotes an example from the initial board.
    moves_pattern = r"(?:[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](?:=[QRBN])?|O-O(?:-O)?)[+#]?(?![\w-])"
    line_pattern = rf"(?<!\d)1\.\s*{moves_pattern}(?:(?:\s*,?\s*)(?:\d+\.{{1,3}}\s*)?{moves_pattern})*"
    for match in re.finditer(line_pattern, answer):
        try:
            parse_line(chess.Board(), question_moves(match.group()))
        except ValueError as error:
            raise SelectionRejected("illegal_opening_example") from error

# Free text remains the model's output. Citation markers identify the exact
# evidence for an assertion; loose citations never establish legality.
_CITATION = re.compile(r"\[\[(e\d+)\]\]")
_STRONG_MOVE = re.compile(r"[KQRBNCFTD][a-h]?[1-8]?x?[a-h][1-8]|[a-h][1-8][a-h][1-8]|x|[=+#]|[O0]-[O0]")
_NUMBERED_LINE = re.compile(r"(?<!\w)\d+\.(?:\.\.)?\s*|(?<!\w)\d+…\s*")
_MOVE_CONTEXT = re.compile(
    r"\b(?:coup|jouer?|jouez|jouant|apres|choisir|repondre|pousser|move|play|after|reply|"
    r"meilleur coup est|best move is)\s*(?::\s*|par\s+)?$"
)
_FORCED = re.compile(
    r"\b(?:force|forcee|forces|forcees|forced|force mate|gagne|gagnent|wins?|garantit|guarantees?)\s+"
    r"(?:la\s+|le\s+|un(?:e)?\s+|du\s+|the\s+|a\s+|an\s+)?"
    r"(?:dame|tour|fou|cavalier|pion|piece|materiel|mat|queen|rook|bishop|knight|pawn|material|mate)\b"
)
_SCORE = re.compile(
    r"[+-]\s*\d|\d+[,.]\d+|\b(?:[+-]?\d+\s*(?:cp|centipions?|centipawns?)|"
    r"(?:profondeur|depth)\s*\d+|(?:mat|mate)\s+(?:en|in)\s+\d+)\b"
)
_TACTICAL = re.compile(
    r"\b(?:capture(?:nt|s)?|prend|prennent|takes?|donne echec|gives check|est mat|is checkmate)\b"
)
_BEST = re.compile(r"\b(?:meilleur coup|premier choix|en tete|top move|best move)\b")
_GUIDED_DISCLOSURE = re.compile(
    r"\b(?:[a-h][1-8]|solution\s+(?:est|:)|seul coup|only move|mat en \d+|mate in \d+)\b|"
    r"\b(?:joue[rz]?|avance[rz]?|deplace[rz]?|pousse[rz]?|play|move|push)\s+"
    r"(?:le |la |les |ton |ta |votre |un |une |the |your |a )?"
    r"(?:pion|dame|roi|fou|tour|cavalier|pawn|queen|king|bishop|rook|knight)\b"
)
_POSITIONAL = re.compile(
    r"\b(?:attaque|attacks|est attaque|is attacked|sans defense|undefended|cloue|pinned|controle|controls|"
    r"menace de|threatens to|faiblesse|weakness|est protege|is defended|"
    r"avantage materiel|material advantage|en prise|king is in check|roi est en echec)\b"
)


def _normalized(text):
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c))


def _sentences(text):
    # Keep SAN move numbers and decimal scores attached to their sentences.
    protected = re.sub(r"(?<![\w.])\d+\.{1,3}(?=\s*(?:[KQRBNCFTD]?[a-h][1-8]|[O0]-[O0]))",
                       lambda match: match[0].replace(".", "\0"), text)
    return [part.replace("\0", ".") for part in re.split(r"\.(?=\s|$)|[!?](?=\s|$)|\n+", protected)]


def _move_tokens(text):
    tokens = []
    for match in re.finditer(_MOVE_TOKEN, text):
        tok = match[0]
        prefix = text[:match.start()]
        if (_STRONG_MOVE.search(tok) or _MOVE_CONTEXT.search(_normalized(prefix))
                or re.match(r"\s+(?:est|is)\s+(?:le |the )?(?:meilleur|best)", _normalized(text[match.end():]))
                or _NUMBERED_LINE.search(prefix[-7:])
                or re.fullmatch(r"[\s`*(),:;.!?]+", text[:match.start()] + text[match.end():] or " ")
                or tokens and re.fullmatch(r"[\s,;…0-9.]+", text[tokens[-1][1]:match.start()])):
            # French piece notation is accepted alongside the engine's English SAN.
            if tok[0] in "CFTD":
                tok = tok.translate(str.maketrans("CFTD", "NBRQ"))
            number = re.search(r"(?<![\w.])(\d+)(\.\.\.|…|\.)\s*$", prefix)
            ply = (int(number[1]), number[2] == ".") if number else None
            tokens.append((match.start(), match.end(), tok.replace("0", "O"), ply))
    return tokens


_MOVE_TOKEN = re.compile(MOVE_PATTERN.pattern.replace("[KQRBN]", "[KQRBNCFTD]"))


def _line_support(text, rows):
    groups = []
    for start, end, token, ply in _move_tokens(text):
        if groups and re.fullmatch(r"[\s,.…\d]+", text[groups[-1][-1][0]:start]):
            groups[-1].append((end, token, ply))
        else:
            groups.append([(end, token, ply)])
    for group in groups:
        query = [(token, ply) for _, token, ply in group]
        def matches(row):
            line = row.get("line", ())
            return any(all((ply is None or ply == (step["number"], step["white"]))
                           and token in (step["uci"], step["san"], step["san"].rstrip("+#"))
                           for (token, ply), step in zip(query, line[i:i + len(query)]))
                       for i in range(len(line) - len(query) + 1))
        if not any(matches(row) for row in rows):
            return False
    return True


def validate_position_answer(data, evidence, *, guided, position_fen=None):
    if isinstance(data, str):
        data = {"answer": data}
    if not isinstance(data, dict) or "answer" not in data:
        raise SelectionRejected("position_answer_shape")
    answer = data["answer"]
    if not isinstance(answer, str) or not 1 <= len(answer.strip()) <= MAX_RESPONSE_CHARACTERS:
        raise SelectionRejected("position_answer_length")
    if guided:
        normal = _normalized(answer)
        if ("[[" in answer or _MOVE_TOKEN.search(answer) or _SCORE.search(normal)
                or _GUIDED_DISCLOSURE.search(normal)):
            raise SelectionRejected("guided_disclosure")
        return answer
    if position_fen is not None:
        from .fact_guard import validate_facts
        validate_facts(answer, chess.Board(position_fen), evidence, history_known=False)
    plain_answer = _CITATION.sub("", answer)
    if "[[" in plain_answer or "]]" in plain_answer or not plain_answer.strip():
        raise SelectionRejected("position_invalid_citation")
    for sentence in _sentences(answer):
        def reject(rule):
            # Useful only for a repair prompt. This fragment is never written to logs.
            error = SelectionRejected(rule)
            error.fragment = sentence.strip()[:480]
            raise error

        ids = _CITATION.findall(sentence)
        if any(key not in evidence for key in ids):
            reject("position_unknown_evidence")
        rows = [evidence[key] for key in ids] if ids else list(evidence.values())
        if not ids and position_fen is not None:
            rows.append({"kind": "board_context", "fen": position_fen})
        plain = _CITATION.sub("", sentence)
        normal = _normalized(plain).strip()
        # FEN counters and Markdown delimiters are not numerical evaluations.
        for row in rows:
            if row.get("fen"):
                normal = normal.replace(row["fen"].casefold(), "")
        normal = normal.replace("**", "").replace("__", "")
        if (not ids and _move_tokens(plain) and _line_support(plain, rows)
                and not _line_support(plain, [row for row in rows if not row.get("hypothesis")])
                and not re.search(r"hypoth|ficti|avaient le trait|had the move|simul", normal)):
            reject("position_hypothetical_scope")
        if not _line_support(plain, rows):
            # An independently proposed legal idea is allowed. A line attributed
            # to the engine or explicitly cited must match the available search.
            attributed = ids or re.search(r"stockfish|moteur|engine|calcul(?:ee?|s)?", normal)
            if attributed or not _legal_proposal(plain, rows):
                reject("position_move_or_line_unverified")
        if re.search(r"\b(?:capturer|prendre|capture|take) (?:le|un|the|a) (?:roi|king)\b", normal) and not re.search(
                r"ne (?:peut|doit) pas|interdit|cannot|never|illegal", normal):
            reject("illegal_king_capture_claim")
        if _SCORE.search(normal) and not _score_supported(normal, rows):
            reject("position_score_unverified")
        if _FORCED.search(normal) or re.search(r"\b(?:gain force|forced win|mat force|forced mate)\b", normal):
            if not re.search(r"\b(?:ne prouve pas|ne demontre pas|does not prove|is not)\b", normal):
                reject("position_forced_result_unverified")
        if _BEST.search(normal) and not re.search(
                r"\b(?:pas|aucun|incertain|difficile|not|no|unclear|difficile)\b", normal):
            leaders = [row["line"][0]["san"].rstrip("+#") for row in rows
                       if row.get("scope") == "all_legal_moves" and row.get("rank", 1) == 1
                       and not row.get("hypothesis") and row.get("line")]
            named_moves = [tok.rstrip("+#") for _, _, tok, _ in _move_tokens(plain)]
            if named_moves and (not leaders or any(token not in leaders for token in named_moves)):
                reject("position_best_move_unverified")
        concrete_tactic = _TACTICAL.search(normal) and (_move_tokens(plain) or
                          re.search(r"\b[a-h][1-8]\b", normal) or re.search(r"stockfish|moteur|engine", normal))
        if concrete_tactic and not _tactical_supported(plain, normal, rows):
            reject("position_tactical_claim_unverified")
        if _POSITIONAL.search(normal) and _relation_contradicted(normal, rows):
            reject("position_claim_mismatched_evidence")
    # Legacy evidence markers remain supported. Free text without them is
    # returned exactly, including its paragraphs, punctuation and whitespace.
    return re.sub(r"[ \t]+(?=[.,;!?])", "", _CITATION.sub("", answer)) if _CITATION.search(answer) else answer

def _legal_proposal(text, rows):
    tokens = _move_tokens(text)
    if not tokens:
        return True
    # Branches separated by prose are independently proposed moves.
    groups = []
    for start, end, token, ply in tokens:
        if groups and re.fullmatch(r"[\s,.…\d]+", text[groups[-1][-1][0]:start]):
            groups[-1].append((end, token, ply))
        else:
            groups.append([(end, token, ply)])
    for group in groups:
        valid = False
        for row in rows:
            if not row.get("fen") or row.get("hypothesis"):
                continue
            board = chess.Board(row["fen"])
            try:
                for _, token, ply in group:
                    if ply is not None and ply != (board.fullmove_number, board.turn):
                        raise ValueError("wrong_turn")
                    move = board.parse_san(token)
                    actual_san = board.san(move)
                    if token.endswith("#") and not actual_san.endswith("#") or token.endswith("+") and not actual_san.endswith(("+", "#")):
                        raise ValueError("false_check_suffix")
                    board.push(move)
            except ValueError:
                continue
            valid = True
            break
        if not valid:
            return False
    return True


def _score_supported(text, rows):
    engine = [row for row in rows if row.get("kind") == "engine"]
    if not engine:
        return False
    values = re.findall(r"[+-]\s*\d+(?:[.,]\d+)?|(?<!\w)\d+[.,]\d+", text)
    centipawns = bool(re.search(r"\b(?:cp|centipions?|centipawns?)\b", text))
    if centipawns:
        values.extend(re.findall(r"(?<![\w+-])(\d+)\s*(?:cp|centipions?|centipawns?)\b", text))
    depths = [int(n) for n in re.findall(r"(?:profondeur|depth)\s*(?:de\s+|:)?\s*(\d+)", text)]
    mates = [int(n) for n in re.findall(r"(?:mat|mate)\s+(?:en|in)\s+(\d+)", text)]
    # Decimal commas/dots and explanatory wording have no effect on validation.
    for value in values:
        numeric = float(value.replace(" ", "").replace(",", "."))
        expected = numeric if centipawns else numeric * 100
        scores = [row["score_white"]["cp"] for row in engine if row["score_white"]["cp"] is not None]
        if re.search(r"ecart|difference|mieux|de plus|better|difference|gap", text):
            scores += [abs(left["score_white"]["cp"] - right["score_white"]["cp"])
                       for left in engine for right in engine
                       if left["fen"] == right["fen"] and left["depth"] == right["depth"]
                       and left["score_white"]["cp"] is not None and right["score_white"]["cp"] is not None]
        if not any(abs(score - expected) < .51 for score in scores):
            return False
    if depths and not all(any(row.get("depth") == depth for row in engine) for depth in depths):
        return False
    if mates:
        side = "Blancs" if re.search(r"(?:blancs|white)", text) else "Noirs" if re.search(r"(?:noirs|black)", text) else None
        if not all(any(row["score_white"]["mate"] is not None
                       and abs(row["score_white"]["mate"]) == mate
                       and (side is None or row["score_white"]["winner"] == side) for row in engine) for mate in mates):
            return False
    return True


def _move_states(rows):
    """Positions attached to verified lines, never positions inferred from prose."""
    for row in rows:
        if not row.get("fen"):
            continue
        board = chess.Board(row["fen"])
        for step in row.get("line", ()):
            move = chess.Move.from_uci(step["uci"])
            if move not in board.legal_moves:
                break
            yield board.copy(stack=False), move, step["san"]
            board.push(move)


def _tactical_supported(plain, text, rows):
    facts = [fact for row in rows for fact in row.get("events", ())]
    if any(text.rstrip(".") == _normalized(fact).rstrip(".") for fact in facts):
        return True
    tokens = [token.rstrip("+#") for _, _, token, _ in _move_tokens(plain)]
    for board, move, san in _move_states(rows):
        matched_move = any(token in (san.rstrip("+#"), move.uci()) for token in tokens)
        target_text = re.split(r"capture(?:nt|s)?|prend|prennent|takes?", text, maxsplit=1)[-1]
        target_squares = re.findall(r"\b[a-h][1-8]\b", target_text)
        if not matched_move and (tokens or chess.square_name(move.to_square) not in target_squares):
            continue
        if re.search(r"capture(?:nt|s)?|prend|prennent|takes?", text):
            if not board.is_capture(move):
                continue
            victim = chess.PAWN if board.is_en_passant(move) else board.piece_type_at(move.to_square)
            # The actor may also be named; the piece after the verb identifies
            # the target when present.
            named = _piece_type(target_text)
            if named is not None and named != victim:
                continue
            if target_squares and chess.square_name(move.to_square) not in target_squares:
                continue
        if re.search(r"donne echec|gives check", text) and not board.gives_check(move):
            continue
        if re.search(r"est mat|is checkmate", text):
            board.push(move)
            if not board.is_checkmate():
                continue
        return True
    return False


def _piece_type(text):
    for kind, name in enumerate(("", "pion|pawn", "cavalier|knight", "fou|bishop", "tour|rook", "dame|queen", "roi|king")):
        if name and re.search(rf"\b(?:{name})\b", text):
            return kind
    return None


def _relation_contradicted(text, rows):
    pattern = (
        r"(?P<piece>pion|cavalier|fou|tour|dame|roi|pawn|knight|bishop|rook|queen|king)"
        r"\s+(?:(?:blanc|noir|white|black)\s+)?(?:(?:en|sur|on|at)\s+)?(?P<origin>[a-h][1-8])"
        r"\s+(?P<relation>attaque|attacks|defend|defends|protege|protects|controle|controls)"
        r"\s+(?:(?:le|la|un|une|the|a)\s+)?"
        r"(?:(?:pion|cavalier|fou|tour|dame|roi|pawn|knight|bishop|rook|queen|king)\s+)?"
        r"(?:(?:en|sur|on|at)\s+)?(?P<target>[a-h][1-8])"
    )
    for match in re.finditer(pattern, text):
        origin, target = (chess.parse_square(match[name]) for name in ("origin", "target"))
        positions = []
        for row in rows:
            if row.get("fen"):
                positions.append(chess.Board(row["fen"]))
        for board, move, _ in _move_states(rows):
            positions.append(board)
            board.push(move)
            positions.append(board)
        supported = False
        for board in positions:
            piece = board.piece_at(origin)
            if piece is None or piece.piece_type != _piece_type(match["piece"]):
                continue
            victim = board.piece_at(target)
            defending = match["relation"] in ("defend", "defends", "protege", "protects")
            attacking = match["relation"] in ("attaque", "attacks")
            if defending and (victim is None or piece.color != victim.color):
                continue
            if attacking and victim is not None and piece.color == victim.color:
                continue
            if target in board.attacks(origin):
                supported = True
                break
        if not supported:
            return True
    return False
