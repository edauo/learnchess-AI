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
    text = re.sub(r"(?<![\w½])[\u2010-\u2014\u2212](?=\d)", "-", text)  # typographic minus: "‑7,06"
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
            # "### 2. c8=R (promotion en tour)": a Markdown heading number, not a move number.
            if number and re.search(r"(?:^|\n)[ \t]*#+[ \t]*$", prefix[:number.start()]):
                number = None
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
            if not line and row.get("text") and len(query) == 1:
                # A cited observation such as "Rxe8 prend une pièce (tour) en e8" names its move.
                return query[0][0] in [token.rstrip("+#") for _, _, token, _ in _move_tokens(row["text"])] or \
                    query[0][0] in [token for _, _, token, _ in _move_tokens(row["text"])]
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
        # "(`e5`, `e2`)": evidence keys quoted in code style are citations, not squares or pawn moves.
        plain = re.sub(r"`(e\d{1,3})`", lambda match: "" if match[1] in evidence else match[0], plain)
        if position_fen is not None:
            # "Nc6 est illégal": a true statement of illegality names a move that no line can hold.
            # The move is checked on the board here and then left out of the line checks below.
            for match in reversed(list(re.finditer(
                    r"(?P<move>" + _MOVE_TOKEN.pattern + r")[*`_\s]+(?:(?:est|serait|is)\s+(?:un coup\s+)?(?:illegal|illégal)|"
                    r"n[’']est pas (?:un coup )?l[eé]gal)|"
                    r"\bne\s+(?:peux|pouvez|peut|peuvent)\s+pas\s+jouer\s+[*`_]*(?P<move2>" + _MOVE_TOKEN.pattern.replace("(?P<", "(?P<b_") + r")",
                    plain, re.I))):
                if match["move"] is None:
                    match = _Named(match, "move2")
                token = match["move"].translate(str.maketrans("CFTD", "NBRQ"))
                try:
                    chess.Board(position_fen).parse_san(token)
                except ValueError:
                    plain = plain[:match.start()] + "ce coup" + plain[match.start("move") + len(match["move"]):]
                else:
                    reject("position_false_illegality")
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
        # A game result ("1-0", "1/2-1/2") and a material count ("+8 points de matériel") are not scores.
        scored = re.sub(r"(?<![\w.])(?:1-0|0-1|1/2-1/2|½-½)(?![\w.])|(?<![\w.])[10][\u2010-\u2014][10](?![\w.])", "", normal)
        if re.search(r"bilan materiel|materiel|material", scored):
            scored = re.sub(r"[+-]\s*\d+\s+points?\b", "", scored)
        if _SCORE.search(scored) and not _score_supported(scored, rows):
            reject("position_score_unverified")
        unforced = re.sub(r"\b(?:aucune?|pas de|sans|no)\s+(?:gain|mat|mate|win)\s+forcee?s?\b|\bno forced (?:mate|win)\b"
                          # "il force la tour noire à venir en e8" compels a piece; it claims no gain.
                          r"|\bforce(?:nt)? (?:la |le )?(?:dame|tour|fou|cavalier|pion|piece|roi)(?: noire?| blanche?)? a\b", "", normal)
        if _FORCED.search(unforced) or re.search(r"\b(?:gain force|forced win|mat force|forced mate)\b", unforced):
            if not re.search(r"\b(?:ne prouve pas|ne demontre pas|does not prove|is not)\b", normal) and \
                    not _forced_mate_supported(plain, normal, rows) and not _piece_win_supported(normal, rows):
                reject("position_forced_result_unverified")
        if _BEST.search(normal) and not re.search(
                r"\b(?:pas|aucun|incertain|difficile|not|no|unclear|difficile)\b", normal):
            leaders = [row["line"][0]["san"].rstrip("+#") for row in rows
                       if row.get("scope") == "all_legal_moves" and row.get("rank", 1) == 1
                       and not row.get("hypothesis") and row.get("line")]
            if not leaders:
                # In a comparison, "meilleur coup" means the best of the compared candidates,
                # each searched by the engine from the same position.
                leaders = _best_candidate(rows)
            named_moves = [tok.rstrip("+#") for _, _, tok, _ in _move_tokens(plain)]
            if named_moves and (not leaders or any(token not in leaders for token in named_moves)):
                reject("position_best_move_unverified")
        # "aucune capture n'est possible" denies a capture; it claims none.
        tactical = re.sub(r"\b(?:aucune?|pas de|sans|ni)\s+captures?\b[^,;]*|"
                          r"\bne\s+peu(?:t|vent)\s+pas\s+(?:capturer|prendre)\b[^,;]*|\bno capture\b[^,;]*", "", normal)
        concrete_tactic = _TACTICAL.search(tactical) and (_move_tokens(plain) or
                          re.search(r"\b[a-h][1-8]\b", tactical) or re.search(r"stockfish|moteur|engine", tactical))
        if concrete_tactic and not _tactical_supported(plain, tactical, rows):
            reject("position_tactical_claim_unverified")
        if _POSITIONAL.search(normal) and _relation_contradicted(normal, rows):
            reject("position_claim_mismatched_evidence")
    # Legacy evidence markers remain supported. Free text without them is
    # returned exactly, including its paragraphs, punctuation and whitespace.
    return re.sub(r"[ \t]+(?=[.,;!?])", "", _CITATION.sub("", answer)) if _CITATION.search(answer) else answer

class _Named:
    """Lets an alternative named group of a match stand for the "move" group."""

    def __init__(self, match, name):
        self._match, self._name = match, name

    def __getitem__(self, key):
        return self._match[self._name if key == "move" else key]

    def start(self, key=0):
        return self._match.start(self._name if key == "move" else key)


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
        if len(group) == 1 and group[0][2] is None:
            # "Ta7", "Dc8": a piece named by its letter and square, as French prose often does.
            # A move onto a square already holding a piece of that type is never legal, so this
            # reading is unambiguous.
            kind = {"N": chess.KNIGHT, "B": chess.BISHOP, "R": chess.ROOK, "Q": chess.QUEEN, "K": chess.KING}.get(group[0][1][0])
            square = re.fullmatch(r"[KQRBN]([a-h][1-8])", group[0][1])
            if kind and square and any(
                    (piece := chess.Board(row["fen"]).piece_at(chess.parse_square(square[1]))) and piece.piece_type == kind
                    for row in rows if row.get("fen")):
                continue
        # "laisse la dame envahir (Qc5, Qc3)": a list of moves taken in order from one verified line.
        names = [token.rstrip("+#") for _, token, _ in group]
        if len(names) >= 2 and any(_subsequence(names, [step["san"].rstrip("+#") for step in row.get("line", ())])
                                   for row in rows if not row.get("hypothesis")):
            continue
        starts = []
        for row in rows:
            if not row.get("fen") or row.get("hypothesis"):
                continue
            starts.append(chess.Board(row["fen"]))
            # A reply such as "Kh8 ou Kf8" after a verified Ne7+ is a proposal in the position
            # that line reaches, not in the root position.
            reached = chess.Board(row["fen"])
            for step in row.get("line", ())[:2]:
                move = chess.Move.from_uci(step["uci"])
                if move not in reached.legal_moves:
                    break
                reached.push(move)
                starts.append(reached.copy(stack=False))
        for start in starts:
            board = start.copy(stack=False)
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


def _best_candidate(rows):
    engine = [row for row in rows if row.get("kind") == "engine" and row.get("scope") == "candidates"
              and row.get("line") and not row.get("hypothesis") and row.get("score_white")]
    if len({row["fen"] for row in engine}) != 1 or len({row["line"][0]["uci"] for row in engine}) < 2:
        return []

    def value(row):
        score, white = row["score_white"], chess.Board(row["fen"]).turn
        if score.get("mate"):
            mover_wins = score.get("winner") == ("Blancs" if white else "Noirs")
            return 10**6 - abs(score["mate"]) if mover_wins else -10**6 + abs(score["mate"])
        cp = score.get("cp") or 0
        return cp if white else -cp

    best = max(value(row) for row in engine)
    return [row["line"][0]["san"].rstrip("+#") for row in engine if value(row) == best]


def _piece_win_supported(text, rows):
    """"Les Blancs gagnent la dame": an engine line where that side captures that piece."""
    claim = re.search(r"\b(blancs|noirs|white|black)\b[^.]{0,40}?\b(?:gagne|gagnent|wins?)\s+(?:la |le |une? |the |a )?"
                      r"(dame|tour|fou|cavalier|pion|queen|rook|bishop|knight|pawn)\b", text)
    if not claim:
        return False
    side = claim[1] in ("blancs", "white")
    kind = _piece_type(claim[2])
    for board, move, _ in _move_states([row for row in rows if row.get("kind") == "engine" and not row.get("hypothesis")]):
        if board.turn == side and board.is_capture(move) and board.piece_type_at(move.to_square) == kind:
            return True
    return False


def _subsequence(names, line):
    position = 0
    for name in names:
        try:
            position = line.index(name, position) + 1
        except ValueError:
            return False
    return True


def _forced_mate_supported(plain, text, rows):
    """A forced mate is proven by an engine line that ends in mate for that side.

    "Re8+ force un mat en 2 coups" is accepted when an engine row starting with Re8+
    reports mate in 2 for the side to move. Other forced gains still need their own proof.
    """
    if not re.search(r"\b(?:mat|mate|checkmate)\b", text):
        return False
    if re.search(r"\b(?:dame|tour|fou|cavalier|pion|piece|materiel|queen|rook|bishop|knight|pawn|material)\b",
                 re.sub(r"(?:mat|mate)\s+(?:en|in)\s+\d+(?:\s+coups?)?", "", text)) and \
            re.search(r"(?:gagne|gagnent|wins?)\s+(?:la |le |un |une |the |a )?(?:dame|tour|fou|cavalier|pion|piece|materiel|queen|rook|bishop|knight|pawn|material)", text):
        return False
    depth = re.search(r"(?:mat|mate)\s+(?:en|in)\s+(\d+)", text)
    named = [token.rstrip("+#") for _, _, token, _ in _move_tokens(plain)]
    for row in rows:
        score = row.get("score_white") or {}
        if row.get("kind") != "engine" or not score.get("mate") or not row.get("line"):
            continue
        if depth and abs(score["mate"]) != int(depth[1]):
            continue
        if named and row["line"][0]["san"].rstrip("+#") not in named and row["line"][0]["uci"] not in named:
            continue
        mover = "Blancs" if chess.Board(row["fen"]).turn else "Noirs"
        if score.get("winner") == mover:
            return True
    return False


def _score_supported(text, rows):
    engine = [row for row in rows if row.get("kind") == "engine"]
    if not engine:
        return False
    # "- 1. c8=Q": a list dash before a move number is not a signed score.
    values = re.findall(r"[+-]\d+(?:[.,]\d+)?|\+\s+\d+(?:[.,]\d+)?|(?<!\w)\d+[.,]\d+", text)
    centipawns = bool(re.search(r"\b(?:cp|centipions?|centipawns?)\b", text))
    if centipawns:
        values.extend(re.findall(r"(?<![\w+.,-])(\d+)\s*(?:cp|centipions?|centipawns?)\b", text))
    depths = [int(n) for n in re.findall(r"(?:profondeur|depth)\s*(?:de\s+|:)?\s*(\d+)", text)]
    mates = [int(n) for n in re.findall(r"(?:mat|mate)\s+(?:en|in)\s+(\d+)", text)]
    # Decimal commas/dots and explanatory wording have no effect on validation.
    for value in values:
        numeric = float(value.replace(" ", "").replace(",", "."))
        # "-7,06 pions (score cp -706)": with a cp unit nearby, each number may still be in pawns.
        expected = [numeric * 100, numeric] if centipawns else [numeric * 100]
        scores = [row["score_white"]["cp"] for row in engine if row["score_white"]["cp"] is not None]
        if re.search(r"ecart|difference|mieux|de plus|better|difference|gap", text):
            scores += [abs(left["score_white"]["cp"] - right["score_white"]["cp"])
                       for left in engine for right in engine
                       if left["fen"] == right["fen"] and left["depth"] == right["depth"]
                       and left["score_white"]["cp"] is not None and right["score_white"]["cp"] is not None]
        # "-7 pions" rounds -7,06: a whole number of pawns is read to the nearest pawn.
        tolerance = 50.5 if re.fullmatch(r"[+-]?\s*\d+", value.strip()) and not centipawns else .51
        if not any(abs(score - target) < tolerance for score in scores for target in expected):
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
    if tokens and (_follow_up_capture(text, tokens, rows) or _reply_capture(text, tokens, rows)):
        return True
    # A cited observation ("Rxe8 prend une pièce (tour) en e8. La pièce qui prend attaque aussi e1")
    # supports a sentence that names only its moves and squares.
    for row in rows:
        if row.get("text") and tokens:
            noted = _normalized(row["text"])
            named = {token.rstrip("+#") for _, _, token, _ in _move_tokens(row["text"])}
            squares = set(re.findall(r"\b[a-h][1-8]\b", text)) - {token[-2:] for token in tokens}
            verb = r"capture(?:nt|s)?|prend|prennent|takes?"
            claimed = _piece_type(re.split(verb, text, maxsplit=1)[-1]) if re.search(verb, text) else None
            stated = _piece_type(re.split(verb, noted, maxsplit=1)[-1]) if re.search(verb, noted) else None
            if set(tokens) <= named and all(square in noted for square in squares) and claimed in (None, stated):
                return True
    for board, move, san in _move_states(rows):
        matched_move = any(token in (san.rstrip("+#"), move.uci()) for token in tokens)
        # The target follows the verb, up to the end of its phrase.
        target_text = re.split(r"[),;|]|\.\s", re.split(r"capture(?:nt|s)?|prend|prennent|takes?", text, maxsplit=1)[-1])[0]
        target_squares = re.findall(r"\b[a-h][1-8]\b", target_text)
        # "donne échec au roi en g8" names the king's square, not the arrival square.
        checked_king = (re.search(r"donne echec|gives check", text) and board.gives_check(move)
                        and chess.square_name(board.king(not board.turn)) in target_squares)
        # "les Noirs capturent simplement la tour": no move or square, but a side and a victim.
        unnamed_capture = (not tokens and not target_squares and _piece_type(target_text) is not None
                           and re.search(r"capture(?:nt|s)?|prend|prennent|takes?", text)
                           and (side := re.search(r"\b(blancs|noirs|white|black)\b[^,;]{0,40}?(?:capture|prend|take)", text))
                           and board.turn == (side[1] in ("blancs", "white")))
        if not matched_move and not unnamed_capture and (tokens or (chess.square_name(move.to_square) not in target_squares
                                                                    and not checked_king)):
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


def _follow_up_capture(text, tokens, rows):
    """"Ne7+ donne échec et force la capture de la dame": the capture is the same side's next move.

    The named move must start a verified line; its check is checked on that move, and the
    capture of the named piece on the same side's following move in the line.
    """
    victim_text = re.search(r"(?:capture|prise|prendre|gain)\s+(?:de\s+)?(?:la |le |l')?(dame|tour|fou|cavalier|pion|queen|rook|bishop|knight|pawn)", text)
    if not victim_text:
        return False
    victim = _piece_type(victim_text[1])
    for row in rows:
        if not row.get("fen") or row.get("hypothesis") or row.get("kind") != "engine":
            continue
        board, moves = chess.Board(row["fen"]), []
        for step in row.get("line", ()):
            move = chess.Move.from_uci(step["uci"])
            if move not in board.legal_moves:
                break
            moves.append((board.copy(stack=False), move))
            board.push(move)
        for index, (before, move) in enumerate(moves[:-2]):
            if before.san(move).rstrip("+#") not in tokens and move.uci() not in tokens:
                continue
            if re.search(r"donne echec|gives check", text) and not before.gives_check(move):
                continue
            later, capture = moves[index + 2]
            if later.is_capture(capture) and later.piece_type_at(capture.to_square) == victim:
                return True
    return False


def _reply_capture(text, tokens, rows):
    """"Après 1. Re7, la tour noire en a7 capture en e7": the reply to the named move captures there."""
    target = re.search(r"(?:capture(?:nt|s)?|prend|prennent|takes?)\s+(?:\w+\s+){0,3}?(?:en|sur|on|at)\s+([a-h][1-8])", text)
    # The capturing side must be named and be the opponent: "la tour noire capture en e7".
    actor = re.search(r"\b(noire?s?|blanche?s?|black|white)\b[^,;]{0,40}?(?:capture|prend|take)", text)
    if not target or not actor:
        return False
    actor_white = actor[1].startswith(("blanc", "white"))
    victim = _piece_type(text[target.start():target.start(1)])
    for row in rows:
        if not row.get("fen") or row.get("hypothesis") or not row.get("line"):
            continue
        board = chess.Board(row["fen"])
        steps = [chess.Move.from_uci(step["uci"]) for step in row["line"]]
        for index, move in enumerate(steps[:-1]):
            if move not in board.legal_moves:
                break
            named = board.san(move).rstrip("+#") in tokens or move.uci() in tokens
            board.push(move)
            reply = steps[index + 1]
            if named and board.turn == actor_white and reply in board.legal_moves and board.is_capture(reply) \
                    and chess.square_name(reply.to_square) == target[1] \
                    and victim in (None, board.piece_type_at(reply.to_square)):
                return True
    return False


def _piece_type(text):
    # The first piece named wins: "capture la tour en e7, les Blancs ont un pion de moins".
    found = [(match.start(), kind) for kind, name in enumerate(
                 ("", "pion|pawn", "cavalier|knight", "fou|bishop", "tour|rook", "dame|queen", "roi|king"))
             if name for match in [re.search(rf"\b(?:{name})\b", text)] if match]
    return min(found)[1] if found else None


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
