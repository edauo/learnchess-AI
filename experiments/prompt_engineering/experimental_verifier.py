"""Experimental recognizer. Passing checks never establishes complete semantic truth."""
import re
import unicodedata

import chess

from backend.coach_orchestrator import normalize_san
from backend.response_validator import (
    SelectionRejected, validate_discussion, validate_opening_examples, validate_position_answer,
)
from .facts_two_pass import augmented_evidence, scenario_board

PIECES = {"pion": chess.PAWN, "cavalier": chess.KNIGHT, "fou": chess.BISHOP, "tour": chess.ROOK,
          "dame": chess.QUEEN, "roi": chess.KING, "pawn": chess.PAWN, "knight": chess.KNIGHT,
          "bishop": chess.BISHOP, "rook": chess.ROOK, "queen": chess.QUEEN, "king": chess.KING}
ENTITY = re.compile(
    r"\b(?P<piece>pion|cavalier|fou|tour|dame|roi|pawn|knight|bishop|rook|queen|king)"
    r"\s+(?:(?P<color>blanc|noir|white|black)\s+)?(?:(?:en|sur|on|at)\s+)?(?P<square>[a-h][1-8])\b"
)
SQUARE = re.compile(r"\b[a-h][1-8]\b")
RELATION = re.compile(r"\b(?:controle|controlent|controls?|attaque|attaquent|attacks?|vise|visent|pointe|surveille|surveillent|defend|defendent|protege)\b")
MOVE_ENTITY = re.compile(r"(?<!\w)(?P<san>[KQRBNCFTD]?[a-h]?[1-8]?x?[a-h][1-8][+#]?|O-O(?:-O)?)(?!\w)")


def normalized(text):
    text = "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c))
    return text.replace("**", "").replace("_", "").replace("’", "'").replace("‑", "-")


def repeated_writing(text, history):
    text = normalized(text)
    sentences = [part.strip() for part in re.split(r"[.!?\n]+", text) if len(part.strip()) > 35]
    duplicates = len(sentences) - len(set(sentences))
    duplicates += sum(bool(normalized(turn["answer"]).strip() == text.strip()) for turn in history)
    formula = len(re.findall(r"\b(?:excellente question|tres bonne question)\b", text))
    return {"exact_repetitions": duplicates, "formulaic_praise": formula}


def verify(text, scenario):
    result = {"errors": [], "warnings": [], "claims_checked": 0,
              "verifier_version": 3,
              "scope": "recognized_deterministic_claims_only",
              "writing": repeated_writing(text if isinstance(text, str) else "", scenario["history"])}
    if not isinstance(text, str) or not text.strip():
        result["errors"].append({"rule": "empty_text", "fragment": ""})
        return result

    def error(rule, fragment, detail=None):
        item = {"rule": rule, "fragment": fragment[:420]}
        if detail is not None:
            item["detail"] = detail
        if item not in result["errors"]:
            result["errors"].append(item)

    try:
        if scenario["general"]:
            validate_discussion(text)
            validate_opening_examples(text)
        else:
            validate_position_answer(text, augmented_evidence(scenario),
                                     guided=scenario["mode"] == "guided", position_fen=scenario["fen"])
    except SelectionRejected as rejection:
        error(rejection.rule, rejection.fragment or text[:200])

    if scenario["mode"] == "guided":
        result["claims_checked"] += 1
        result["passed_detected_checks"] = not result["errors"]
        return result

    root = scenario_board(scenario)
    positions = [root]
    for candidate in scenario["candidates"]:
        after = root.copy()
        after.push_san(normalize_san(candidate))
        positions.append(after)
    clean = normalized(text)
    entities = list(ENTITY.finditer(clean))
    for match in entities:
        kind = PIECES[match["piece"]]
        origin = chess.parse_square(match["square"])
        color = None if match["color"] is None else match["color"] in ("blanc", "white")
        if not scenario["general"]:
            result["claims_checked"] += 1
            actual = [board for board in positions if (piece := board.piece_at(origin))
                      and piece.piece_type == kind and (color is None or piece.color == color)]
            if not actual:
                error("piece_square_mismatch", match[0], "Pièce absente des positions courante ou candidate.")
        tail = clean[match.end():]
        clause = re.split(r"[.!?\n]", tail, maxsplit=1)[0][:220]
        relation = RELATION.search(clause)
        if relation:
            targets = SQUARE.findall(clause[relation.end():])
            # Stop at the next named piece to avoid attributing its later square
            # to the first piece in a comparison sentence.
            following = ENTITY.search(clause, relation.end())
            if following:
                targets = SQUARE.findall(clause[relation.end():following.start()])
                targets.append(following["square"])
            for name in dict.fromkeys(targets):
                target = chess.parse_square(name)
                board_candidates = positions
                if scenario["general"] and kind == chess.KNIGHT:
                    bare = chess.Board.empty()
                    bare.set_piece_at(origin, chess.Piece(kind, chess.WHITE))
                    board_candidates = [bare]
                elif scenario["general"]:
                    result["warnings"].append({"rule": "general_geometry_needs_context", "fragment": match[0]})
                    continue
                result["claims_checked"] += 1
                before, after = clause[:relation.start()], clause[relation.end():]
                negated = bool(
                    re.search(r"\bne\s*(?:(?:le|la|les)\s+)?$", before) and re.match(r"\s+pas\b", after)
                    or re.search(r"\b(?:not|never|cannot)\s*$", before)
                )
                supported = any(board.piece_type_at(origin) == kind and target in board.attacks(origin)
                                for board in board_candidates)
                if supported == negated:
                    error("attacked_square_mismatch", match[0]+clause, {"origin": match["square"], "target": name})

    # A SAN subject such as "Nf3 contrôle e4 et d5" also identifies the moved
    # piece. The subject must be one of the moves actually under discussion.
    for match in MOVE_ENTITY.finditer(text.replace("**", "")):
        san = normalize_san(match["san"]).rstrip("+#")
        if san not in {normalize_san(move).rstrip("+#") for move in scenario["candidates"]}:
            continue
        tail = text.replace("**", "")[match.end():]
        clause = normalized(re.split(r"[.!?\n]", tail, maxsplit=1)[0]).lstrip()[:180]
        relation = RELATION.match(clause)
        if not relation:
            continue
        move = root.parse_san(san)
        after = root.copy()
        after.push(move)
        for name in set(SQUARE.findall(clause[relation.end():])):
            result["claims_checked"] += 1
            if chess.parse_square(name) not in after.attacks(move.to_square):
                error("move_attack_mismatch", san+clause, {"target": name})

    # A statement that a move frees a stationary piece is checked against
    # the actual change in its accessible squares, independently of prose style.
    if not scenario["general"] and len(scenario["candidates"]) == 1:
        after = positions[-1]
        for match in re.finditer(
                r"\b(?:libere|degage)\s+(?:aussi\s+)?(?:le|la|un|une)\s+"
                r"(?P<piece>fou|tour|dame|cavalier)\s+(?:(?:en|de|sur)\s+)?(?P<square>[a-h][1-8])", clean):
            square = chess.parse_square(match["square"])
            piece = root.piece_at(square)
            if piece and piece.piece_type == PIECES[match["piece"]] and after.piece_at(square) == piece:
                result["claims_checked"] += 1
                before_access = root.attacks(square) & ~root.occupied_co[piece.color]
                after_access = after.attacks(square) & ~after.occupied_co[piece.color]
                if not after_access - before_access:
                    error("piece_not_freed_by_move", match[0], {"candidate": scenario["candidates"][0]})

    if not scenario["general"] and re.search(r"position[^.\n]{0,100}italien", clean):
        history = scenario_board(scenario).move_stack
        replay = scenario_board(scenario).root()
        developed_bishop = False
        for move in history:
            if replay.piece_type_at(move.from_square) == chess.BISHOP and move.to_square == chess.C4:
                developed_bishop = True
            replay.push(move)
        result["claims_checked"] += 1
        if not developed_bishop:
            error("opening_label_mismatch", "Le développement caractéristique du fou en c4 n’apparaît pas dans la partie.")

    # Verify the directions of explicit castling trajectories independently
    # of whether castling can be played on this particular turn.
    for paragraph in re.split(r"\n\s*\n", clean):
        if not re.search(r"roqu|castl", paragraph):
            continue
        for piece, origin, target in re.findall(
                r"\b(roi|tour|king|rook)\b[^.\n]{0,45}?([a-h][1-8])\s+(?:vers|a|to|jusqu'a)\s+([a-h][1-8])", paragraph):
            result["claims_checked"] += 1
            permitted = {
                "roi": {("e1", "g1"), ("e1", "f1"), ("f1", "g1"), ("e1", "c1"), ("e1", "d1"), ("d1", "c1"),
                        ("e8", "g8"), ("e8", "f8"), ("f8", "g8"), ("e8", "c8"), ("e8", "d8"), ("d8", "c8")},
                "tour": {("h1", "f1"), ("a1", "d1"), ("h8", "f8"), ("a8", "d8")},
            }
            kind = "roi" if piece in ("roi", "king") else "tour"
            if (origin, target) not in permitted[kind]:
                error("castling_trajectory_mismatch", paragraph, {"piece": piece, "from": origin, "to": target})
        immediate_castle = re.search(
            r"(?:roque|castling) (?:est |is )?(?:legal|possible) (?:ici|maintenant|now|here)|"
            r"(?:je peux|on peut|vous pouvez|il est possible de) roquer (?:ici|maintenant)", paragraph)
        if immediate_castle:
            result["claims_checked"] += 1
            legal_castles = [move for move in root.legal_moves if root.is_castling(move)]
            if "petit roque" in paragraph:
                legal_castles = [move for move in legal_castles if root.is_kingside_castling(move)]
            elif "grand roque" in paragraph:
                legal_castles = [move for move in legal_castles if root.is_queenside_castling(move)]
            if not legal_castles:
                error("castling_not_legal_now", paragraph)

    if re.search(r"pieces lourdes\s*\([^)]*(?:fous?|cavaliers?)", clean):
        result["claims_checked"] += 1
        error("minor_piece_classification", "Fous et cavaliers sont des pièces mineures.")
    # Strategy, analogies and causal claims outside these recognizers remain
    # explicitly outside the deterministic coverage.
    result["warnings"].append({"rule": "strategic_interpretations_require_review"})
    result["passed_detected_checks"] = not result["errors"]
    return result
