"""Convertit un contexte XAI-Stockfish en preuves lisibles par les validateurs de test/.

XAI-Stockfish vérifie ce qu'on donne au modèle (en amont). Les validateurs de test/
(fact_guard, factual_validation, response_validator) vérifient ce que le modèle
répond (en aval). Ce module relie les deux : les lignes vérifiées par XAI deviennent
des lignes de PositionEvidence, que les validateurs savent rejouer.

Le module XAI n'est pas copié ici. Son dossier est cherché dans XAI_STOCKFISH_DIR,
puis à côté de test/ sous le nom LearnChessAI-XAI-Stockfish.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import chess

from backend.position_evidence import PositionEvidence

ROOT = Path(__file__).resolve().parents[1]


def xai_dir() -> Path | None:
    for candidate in (os.getenv("XAI_STOCKFISH_DIR"), ROOT.parent / "LearnChessAI-XAI-Stockfish"):
        if candidate and (Path(candidate) / "xai" / "verified_context.py").is_file():
            return Path(candidate).resolve()
    return None


def load_xai():
    """Importe build_context et ContextRequest, ou lève ImportError avec une raison claire."""
    folder = xai_dir()
    if folder is None:
        raise ImportError("XAI-Stockfish introuvable : définir XAI_STOCKFISH_DIR")
    if str(folder) not in sys.path:
        sys.path.append(str(folder))  # en dernier : backend/ et rag/ de test/ restent prioritaires
    from api.context_schemas import ContextRequest  # noqa: E402
    from core.stockfish_engine import StockfishEngine  # noqa: E402
    from xai.verified_context import build_context  # noqa: E402
    return ContextRequest, build_context, StockfishEngine, folder


def _get(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _dump(obj):
    return obj.model_dump(mode="json") if hasattr(obj, "model_dump") else obj


def _parse(board, tokens):
    """Rejoue une suite UCI ou SAN ; s'arrête au premier coup illégal comme XAI."""
    current, moves = board.copy(), []
    for token in tokens:
        try:
            move = chess.Move.from_uci(token)
            if move not in current.legal_moves:
                raise ValueError
        except ValueError:
            try:
                move = current.parse_san(token)
            except ValueError:
                break
        moves.append(move)
        current.push(move)
    return moves


def to_evidence(context, evidence: PositionEvidence | None = None) -> dict:
    """Ajoute les lignes vérifiées par XAI et renvoie le dictionnaire de preuves de test/."""
    ctx = _dump(context)
    evidence = evidence or PositionEvidence()
    fen = _get(_get(ctx, "position") or {}, "fen")
    if not fen:
        return evidence.rows
    root = chess.Board(fen)
    seen = set()

    def add(moves, kind, **data):
        key = tuple(m.uci() for m in moves)
        if moves and key not in seen:
            seen.add(key)
            evidence.line(root, moves, kind, source="xai_stockfish", **data)

    # 1. Coups candidats : un demi-coup, plus la réponse quand XAI prouve qu'elle est unique.
    for fact in ctx.get("verified_facts", []):
        value = fact.get("value") or {}
        if fact.get("type") != "move" or fact.get("ply") != 1 or not value.get("uci"):
            continue
        moves = _parse(root, [value["uci"]])
        replies = list(((value.get("state") or {}).get("legal_moves") or {}).keys())
        if moves and len(replies) == 1:
            after = root.copy()
            after.push(moves[0])
            reply = chess.Move.from_uci(replies[0])
            if reply in after.legal_moves:
                moves.append(reply)
        add(moves, "xai_candidate", fact_ids=[fact["id"]], candidate_id=fact.get("candidate_id"))

    # 2. Branches rejouées par XAI (variantes fournies ou PV de Stockfish).
    for branch in ctx.get("branches", []):
        moves = _parse(root, branch.get("moves") or [])
        add(moves, "xai_branch", fact_ids=branch.get("step_ids") or [], branch_id=branch.get("id"),
            all_replies_forced=branch.get("all_replies_forced"), result=branch.get("result"))

    # 3. Scores Stockfish : format score_white de test/ (cp, mate, winner), rang MultiPV conservé.
    engine = ctx.get("engine") or {}
    if engine.get("score_perspective") == "white":
        for rank, row in enumerate((engine.get("legal_moves") or {}).values(), start=1):
            moves = _parse(root, row.get("principal_variation_uci") or [row["uci"]])
            mate = row.get("mate_in")
            score = {"cp": None if mate is not None else row.get("score_cp"), "mate": mate,
                     "winner": None if mate is None else ("Blancs" if mate > 0 else "Noirs")}
            key = ("engine",) + tuple(m.uci() for m in moves)
            if moves and key not in seen:
                seen.add(key)
                evidence.line(root, moves, "engine", source="xai_stockfish", scope="all_legal_moves",
                              roots=[], depth=engine.get("depth"), score_white=score,
                              score_statement=None, rank=rank, hypothesis=None)
    return evidence.rows
