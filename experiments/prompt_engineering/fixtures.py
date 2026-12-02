"""Freeze validated fixtures once, then replay the same facts for every arm."""
import hashlib
import json
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

import chess

from backend.chess_analysis import color_name, move_line
from backend.coach_tools import score_statement
from backend.position_evidence import PositionEvidence
from backend.response_validator import validated_line
from backend.stockfish_service import Stockfish, engine_path
from rag.ingestion import INDEX
from rag.retriever import retrieve

from .examples import EXAMPLES
from .scenarios import SCENARIOS

ROOT = Path(__file__).resolve().parent


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def board_for(scenario):
    board = chess.Board()
    for san in scenario["setup"]:
        board.push_san(san)
    if not board.is_valid():
        raise ValueError("invalid_scenario")
    return board


def validate_examples():
    for example in EXAMPLES:
        board = chess.Board(example.get("fen", chess.STARTING_FEN))
        for san in example.get("setup", ()):
            board.push_san(san)
        if not board.is_valid():
            raise ValueError(example["id"])
        states = [board.copy()]
        for san in example.get("line", ()):
            board.push_san(san)
            states.append(board.copy())
        for check in example.get("checks", ()):
            current = states[check["after"]]
            if "origin" in check:
                if not current.piece_at(chess.parse_square(check["origin"])):
                    raise ValueError(example["id"])
                for target in check["targets"]:
                    if chess.parse_square(target) not in current.attacks(chess.parse_square(check["origin"])):
                        raise ValueError(example["id"])
            if "mate" in check and current.is_checkmate() != check["mate"]:
                raise ValueError(example["id"])
            if "check" in check and current.is_check() != check["check"]:
                raise ValueError(example["id"])
            if "pinned" in check:
                square = chess.parse_square(check["pinned"])
                if not current.is_pinned(current.color_at(square), square):
                    raise ValueError(example["id"])
        for san in example.get("alternatives", ()):
            states[0].parse_san(san)
        for check in example.get("alternative_checks", ()):
            current = states[0].copy()
            current.push_san(check["move"])
            if not all(chess.parse_square(target) in current.attacks(chess.parse_square(check["origin"]))
                       for target in check["targets"]):
                raise ValueError(example["id"])


def validate_frozen(data):
    if data["version"] != 1 or len(data["scenarios"]) != 20:
        raise ValueError("invalid_fixture_set")
    ids = set()
    for scenario in data["scenarios"]:
        if scenario["id"] in ids:
            raise ValueError("duplicate_scenario")
        ids.add(scenario["id"])
        board = board_for(scenario)
        if board.fen() != scenario["fen"]:
            raise ValueError("fen_history_mismatch")
        for san in scenario["candidates"]:
            board.parse_san(san)
        for row in scenario["evidence"].values():
            reference = chess.Board(row["fen"])
            if not reference.is_valid():
                raise ValueError("invalid_evidence_fen")
            if row["kind"] == "engine":
                validated_line(reference, {"line": row["line"]})
    if data["fixture_hash"] != digest(data["scenarios"]):
        raise ValueError("fixture_hash_mismatch")


async def prepare(destination, *, overwrite=False):
    destination = Path(destination)
    if destination.exists() and not overwrite:
        raise ValueError("Fichier figé existant. Utilisez un autre chemin pour une nouvelle version.")
    validate_examples()
    engine = Stockfish(engine_path(), depth=12, seconds=.35)
    scenarios = deepcopy(SCENARIOS)
    try:
        for scenario in scenarios:
            board = board_for(scenario)
            evidence = PositionEvidence()
            scenario.update(fen=board.fen(), side_to_move=color_name(board.turn),
                            recent_moves=move_line(board.root(), board.move_stack)[-6:])
            if not scenario["general"]:
                roots = [board.parse_san(move) for move in scenario["candidates"]]
                results = await engine.analyse_multi(board, roots or None, count=max(1, len(roots)))
                for rank, result in enumerate(results, 1):
                    evidence.engine(board, result, roots or None, score_statement(result), rank=rank)
                # An unrestricted reference keeps move-quality claims distinct
                # from ranking only the proposed candidates.
                if roots:
                    reference, = await engine.analyse_multi(board)
                    evidence.engine(board, reference, None, score_statement(reference))
            scenario["evidence"] = evidence.rows
            scenario["rag"] = retrieve(scenario["question"], index=INDEX, with_scores=True)
            scenario["verified_facts"] = [event for row in evidence.rows.values() for event in row["events"]]
        result = {
            "version": 1, "created_utc": datetime.now(timezone.utc).isoformat(),
            "scenario_source_hash": digest(SCENARIOS), "library_hash": digest(EXAMPLES),
            "fixture_hash": digest(scenarios), "scenarios": scenarios,
            "engine": {"name": engine.engine.id if engine.engine else {}, "depth_limit": 12, "seconds_limit": .35,
                       "binary_sha256": hashlib.sha256(Path(engine_path()).read_bytes()).hexdigest()},
            "rag": {"mode": "frozen_lexical", "index_sha256": hashlib.sha256(INDEX.read_bytes()).hexdigest()},
        }
        validate_frozen(result)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    finally:
        await engine.close()
    return result
