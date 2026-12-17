"""Conservative deterministic guards for factual claims in otherwise free prose."""
import re
import chess
from .chess_analysis import material, parse_line, question_moves
from .response_validator import SelectionRejected, _normalized, _move_tokens


def plain(text):
    # Typographic minus signs and dashes before a number are a minus ("‑7,06", "–5,11").
    return re.sub(r'(?<![\w½])[\u2010-\u2014\u2212](?=\d)', '-', re.sub(r'[`*_]', '', text))


def reject(rule, fragment):
    error = SelectionRejected(rule)
    error.fragment = fragment[:480]
    raise error


def tokens(text):
    return [token for _, _, token, _ in _move_tokens(plain(text))]


def branches(board, evidence):
    result = [(board.copy(), [])]
    for row in evidence.values():
        if row.get('hypothesis') or not row.get('fen') or not row.get('line'):
            continue
        start = chess.Board(row['fen'])
        moves = []
        for step in row['line']:
            move = chess.Move.from_uci(step['uci'])
            check = start.copy()
            for previous in moves:
                check.push(previous)
            if move not in check.legal_moves:
                break
            moves.append(move)
        if moves:
            result.append((start, moves))
    return result


def explicit_lines(text, board):
    # Only contiguous sequences, never unrelated moves mentioned in prose.
    groups = []
    for begin, end, token, _ in _move_tokens(plain(text)):
        if groups and re.fullmatch(r'[\s,;.…0-9]+', plain(text)[groups[-1][-1][1]:begin]):
            groups[-1].append((begin, end, token))
        else:
            groups.append([(begin, end, token)])
    starts = [board.copy()]
    if board.move_stack:
        previous = board.copy(); previous.pop(); starts.append(previous)
    result = []
    for group in groups:
        if len(group) < 2:
            continue
        for start in starts:
            try:
                line = parse_line(start, [x[2] for x in group])
            except ValueError:
                continue
            result.append((start, line))
            break
    return result


def validate_facts(text, board, evidence=None, *, general=False, history_known=True):
    if not isinstance(text, str):
        return
    evidence = evidence or {}
    clean = plain(text)
    normal = _normalized(clean)
    # A FEN asserted as current must match all six fields. Historical FENs
    # require an explicit historical label and a legally replayed game position.
    history_fens = {board.fen()}
    replay = board.root()
    history_fens.add(replay.fen())
    for move in board.move_stack:
        replay.push(move); history_fens.add(replay.fen())
    fen_pattern = r'(?:[prnbqkPRNBQK1-8]+/){7}[prnbqkPRNBQK1-8]+ [wb] (?:[KQkq]+|-) (?:[a-h][36]|-) \d+ \d+'
    for match in re.finditer(fen_pattern, clean):
        if match[0] == board.fen():
            continue
        prefix = _normalized(clean[max(0, match.start()-120):match.start()])
        historical = re.search(r'ancien|historique|avant ce coup|earlier|previous|historical', prefix)
        theoretical = general and re.search(r'exemple|theorique|example|theoretical', prefix)
        if not theoretical and not (historical and match[0] in history_fens):
            reject('fact_stale_fen', match[0])

    numbered = re.compile(r'(?<!\d)1\.\s*(?:[KQRBNCFTD]?[a-h]?[1-8]?x?[a-h][1-8][+#]?)(?:(?:\s+)(?:\d+\.{1,3}\s*)?(?:[KQRBNCFTD]?[a-h]?[1-8]?x?[a-h][1-8][+#]?|O-O(?:-O)?))*')
    for match in numbered.finditer(clean) if history_known else ():
        prefix = _normalized(clean[max(0, match.start()-160):match.start()])
        actual = re.search(r'ont joue|avez joue|as joue|coups joues|notre partie|historique|played moves|you played', prefix)
        hypothetical = re.search(r'exemple|theorique|imagin|example|theoretical', prefix)
        if actual and not hypothetical:
            try:
                line = parse_line(board.root(), tokens(match[0]))
            except ValueError:
                reject('fact_played_history', match[0])
            if line != board.move_stack[:len(line)]:
                reject('fact_played_history', match[0])

    # Explicit signed score + a claimed beneficiary. Keep the number attached
    # across a sentence boundary; distinguish relative improvement from advantage.
    score_pattern = r'(?<![\w])(?P<score>[+-]\s*\d+(?:[.,]\d+)?|\d+[.,]\d+)(?!\d)'
    for match in re.finditer(score_pattern, normal):
        context = normal[max(0, match.start()-100):match.end()+320]
        if not re.search(r'evaluation|score|point de vue|white perspective', context):
            continue
        value = float(match['score'].replace(' ', '').replace(',', '.'))
        if re.search(r'point de vue (?:des )?noirs|black perspective', context):
            value = -value
        tail = normal[max(0, match.start()-100):match.end()+320]
        tail = tail.replace(match[0], '', 1)
        next_score = re.search(score_pattern, tail)
        if next_score:
            tail = tail[:next_score.start()]
        for clause in re.split(r'[.!?\n]', tail):
            if not re.search(r'\b(?:avantage|desavantage|favorable|defavorable|better|worse|advantage|disadvantage|winning)\b|moins bien', clause):
                continue
            if re.search(r'pas |aucun|sans |not |no |par rapport|relatif|moins mauvais|compared|relative|materiel|material', clause):
                continue
            white = bool(re.search(r'blanc|white', clause))
            black = bool(re.search(r'noir|black', clause))
            unfavorable = bool(re.search(r'desavantage|defavorable|worse|disadvantage|moins bien', clause))
            beneficiary_white = (not white) if unfavorable else white
            if white != black and (value == 0 or value < 0 and beneficiary_white or value > 0 and not beneficiary_white):
                reject('fact_score_perspective', clause)

    verified = branches(board, evidence)
    explicit = explicit_lines(clean, board)
    # Quantified material changes need an exact replay, not an evaluation score.
    number = r'(?:\d+(?:[.,]\d+)?|un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|one|two|three|four|five)'
    amounts = list(re.finditer(r'\b('+number+r')\s+(points?|pions?|pawns?)\b', normal))
    words = dict(un=1,une=1,deux=2,trois=3,quatre=4,cinq=5,six=6,sept=7,huit=8,neuf=9,one=1,two=2,three=3,four=4,five=5)
    for match in amounts:
        local = normal[max(0,match.start()-180):match.end()+160]
        if not re.search(r'bilan|materiel|material|gagn|gain|recuper|wins?|los[es]|perd', local):
            continue
        # Sign and beneficiary come from the clause of the number only: "Re7 perd la tour"
        # in the previous sentence must not flip "5 points en faveur des Noirs".
        begin = max([normal.rfind(mark, 0, match.start()) for mark in '.!?\n|;'] + [-1]) + 1
        ends = [i for i in (normal.find(mark, match.end()) for mark in '.!?\n|;') if i != -1]
        clause = normal[begin:min(ends) if ends else len(normal)]
        # "un avantage décisif (≈ 7 pions)" is an evaluation; "un avantage matériel de 9 points" is not.
        if re.search(r'ecart|evaluation|score|point de vue|centipion|avantage(?! materiel)|advantage(?! in material)', clause) and not re.search(r'bilan materiel|gain materiel|material balance', clause):
            continue
        if match[2].startswith(('pion', 'pawn')) and (
                re.search(r'[+-]\s*$', normal[max(0, match.start()-3):match.start()]) or re.search(r'[.,]\d', match[1])):
            continue  # "-7 pions", "8,7 pions": an evaluation in pawns, not a pawn count
        value = words.get(match[1])
        if value is None:
            value = float(match[1].replace(',', '.'))
        white = bool(re.search(r'en faveur des blancs|pour les blancs|blancs (?:gagn|recuper)|white', clause))
        black = bool(re.search(r'en faveur des noirs|pour les noirs|noirs (?:gagn|recuper)|black', clause))
        if re.search(r'deficit|perte|perdu|perd|loss|lose', clause) and not re.search(r'en faveur des', clause):
            value = -abs(value)
        # A number may describe a line written in the answer or a verified evidence line.
        candidates = explicit + [(start,line) for start,line in verified if line]
        deltas = []
        for start, line in candidates:
            end = start.copy()
            for move in line:
                end.push(move)
            options = [material(end)-material(start)]
            if match[2].startswith(('pion','pawn')):
                # "5 pions" can count pawns or give a piece's value in pawns ("une tour (5 pions)").
                options.append(len(end.pieces(chess.PAWN, chess.WHITE))-len(start.pieces(chess.PAWN, chess.WHITE))
                               -len(end.pieces(chess.PAWN, chess.BLACK))+len(start.pieces(chess.PAWN, chess.BLACK)))
            for delta in options:
                deltas.append(delta if white and not black else -delta if black and not white else delta*(1 if board.turn else -1))
        if not candidates or not any(abs(delta-value)<.01 for delta in deltas):
            reject('fact_material_change', clean[max(0,match.start()-180):match.end()+160])

    # A PV is not a forced line. Specific 'must play' claims require a unique
    # legal response in the verified position before the named move.
    paragraphs = clean.split('\n')
    for index, paragraph in enumerate(paragraphs):
        statement = _normalized(paragraph)
        if re.search(r'pas force|pas impose|pas oblig|not forced|not mandatory|ne prouve pas|ne signifie pas'
                     r'|pas de (?:suite|variante|reponse) forcee|aucune? (?:suite|variante|reponse) forcee'
                     r'|(?:suite|variante|reponse) forcee\W+aucune', statement):
            continue
        # "le seul coup qui gagne", "seul coup gagnant": a judgement on quality, checked as a
        # best-move or result claim elsewhere, not a claim that only one legal move exists.
        statement = re.sub(r"seul coup (?:qui|gagnant|a |pour |capable|permettant|conservant)", "coup qualifie ", statement)
        forcing = r'variante forcee|suite forcee|ligne forcee|reponse forcee|seul coup|seule reponse|only move|only reply|forced line|forced reply|doi(?:t|vent) (?:se )?(?:deplacer|jouer|aller)|must (?:move|play)|ne peu(?:t|vent) que'
        if not re.search(forcing, statement):
            continue
        if not tokens(paragraph) and len(paragraph.strip()) < 80:
            # A heading such as "2. La réponse forcée des Noirs" names its moves in what follows.
            found = False
            for following in paragraphs[index + 1:index + 8]:
                if found and following.strip() and not tokens(following):
                    break  # a quoted line ends at the first paragraph without moves
                paragraph += ' ' + following
                found = found or bool(tokens(following))
                if found and not re.search(r'variante forcee|suite forcee|ligne forcee|forced line', statement):
                    break
            statement = re.sub(r"seul coup (?:qui|gagnant|a |pour |capable|permettant|conservant)", "coup qualifie ",
                               _normalized(paragraph))
        forced = list(re.finditer(forcing, statement))[-1]  # the last forcing words govern
        after_tokens = tokens(paragraph[forced.start():])  # same offsets: only accents are removed
        before_tokens = tokens(paragraph[:forced.start()])
        whole_line = re.search(r'variante forcee|suite forcee|ligne forcee|forced line', forced[0])
        destination = re.match(r'\W*(?:\w+\W+){0,3}?(?:sur|en|vers|to)\s+([a-h][1-8])', statement[forced.end():])
        if whole_line:
            # A forced line: every reply by the defending side must be its only legal move.
            named = after_tokens
        elif destination and not re.match(r'[^a-h]{0,20}[KQRBNCFTD]?[a-h]?[1-8]?x?[a-h][1-8]', statement[forced.end():destination.start(1)]):
            named = []  # "doit aller en a6"
        else:
            # Only the move named right after the forcing words must be unique; the moves that set
            # up the position ("Après c8=R, le seul coup est Ka6") need not be.
            named = after_tokens[:1] or before_tokens[-1:]  # "Rxe8 est le seul coup légal"
        # "1. c8=R Ka6 (seul coup légal) 2. Ra8#": the remark qualifies the move before it.
        aside = re.search(r'(\S+)\s*\((?:le |la |c.est le |c.est la )?(?:seul(?:e)? (?:coup|r[ée]ponse)|only (?:move|reply))[^)]*\)', paragraph, re.I)
        if aside and tokens(aside[1]):
            named, whole_line = tokens(aside[1]), None
        only = list(board.legal_moves)
        supported = not whole_line and len(only) == 1 and (not named or board.san(only[0]) in named or only[0].uci() in named)
        for start, line in [] if supported else [*verified, *explicit]:
            replay = start.copy()
            sans = []
            for move in line:
                sans.append((replay.san(move), move.uci(), replay.legal_moves.count(), chess.square_name(move.to_square)))
                replay.push(move)
            if whole_line:
                keys = [token.rstrip('+#') for token in named]
                for offset in range(len(sans)):
                    window = sans[offset:offset + len(keys)]
                    if len(keys) >= 2 and len(window) == len(keys) and all(
                            key in (san.rstrip('+#'), uci) for key, (san, uci, _, _) in zip(keys, window)):
                        # Replies are the 2nd, 4th... moves of the quoted line.
                        supported = all(count == 1 for _, _, count, _ in window[1::2])
                        break
            elif not named and not destination:
                # "La seule réponse légale est la capture de la tour": the reply of a verified line.
                if len(sans) >= 2 and sans[1][2] == 1 and (
                        not re.search(r'captur|prend', statement) or 'x' in sans[1][0]):
                    supported = True
            else:
                for san, uci, count, square in sans:
                    if (san in named or uci in named or san.rstrip('+#') in named
                            or not named and destination and square == destination[1]):
                        supported = count == 1
                        break
            if supported:
                break
        if not supported:
            reject('fact_unproven_forced_line', paragraph)
