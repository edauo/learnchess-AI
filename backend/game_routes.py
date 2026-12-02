import asyncio
import hashlib
import hmac
import io
import secrets
from typing import Literal

import chess
import chess.pgn
from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field

from .chess_analysis import position
from .game_store import GameError, MAX_PLIES
from .stockfish_service import EngineUnavailable

router = APIRouter(prefix="/api/games")


class NewGame(BaseModel):
    start: str = Field(default=chess.STARTING_FEN, max_length=160)
    mode: Literal["local", "engine"] = "local"
    player: Literal["white", "black"] = "white"
    level: int = Field(default=10, ge=0, le=20)


class Revision(BaseModel):
    revision: int = Field(ge=0)


class GameMove(Revision):
    move: str = Field(pattern=r"^[a-h][1-8][a-h][1-8][qrbn]?$")
    from_ply: int | None = Field(default=None, ge=0)
    proposal: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")


class DrawClaim(Revision):
    intended: str | None = Field(default=None, pattern=r"^[a-h][1-8][a-h][1-8][qrbn]?$")


class GamePGN(BaseModel):
    pgn: str = Field(min_length=1, max_length=100000)


def proposal(secret, key, revision, move):
    return hmac.new(secret, f"{key}:{revision}:{move}".encode(), hashlib.sha256).hexdigest()


def new_proposal_key():
    return secrets.token_bytes(32)


@router.get("")
def list_games(request: Request, limit: int = 30, offset: int = 0):
    if not 1 <= limit <= 100 or offset < 0:
        raise GameError(422, "Pagination invalide.")
    return request.app.state.games.list(limit, offset)


@router.post("", status_code=201)
def create_game(request: Request, data: NewGame):
    try:
        board = position(data.start, [])
    except ValueError as error:
        raise GameError(422, "Position FEN invalide.") from error
    settings = {"mode": data.mode}
    if data.mode == "engine":
        settings.update(player=data.player, level=data.level)
    return request.app.state.games.create(board, **settings)


@router.post("/import", status_code=201)
def import_game(request: Request, data: GamePGN):
    text = io.StringIO(data.pgn.lstrip("\ufeff"))
    try:
        game = chess.pgn.read_game(text)
        if (game is None or game.errors or game.headers.get("Variant", "Standard") not in ("Standard", "Chess")
                or chess.pgn.read_game(text) is not None):
            raise ValueError
        moves = [move.uci() for move in game.mainline_moves()]
        if len(moves) > MAX_PLIES or (not moves and not data.pgn.lstrip("\ufeff \t\r\n").startswith("[")):
            raise ValueError
        board = position(game.board().fen(), moves)
        result = game.headers.get("Result", "*")
        if result not in ("*", "1-0", "0-1", "1/2-1/2") or board.is_game_over() and result not in ("*", board.result()):
            raise ValueError
        termination = "RESIGNATION" if result in ("1-0", "0-1") and game.headers.get("Termination") == "resignation" else None
    except (ValueError, IndexError) as error:
        raise GameError(422, "PGN invalide. Importez une seule partie d’échecs classiques.") from error
    return request.app.state.games.create(board, imported=True, result=result, termination=termination)


@router.get("/{key}")
def get_game(request: Request, key: str, ply: int | None = None):
    return request.app.state.games.get(key, ply)


@router.get("/{key}/pgn")
def export_game(request: Request, key: str):
    record = request.app.state.games.read(key)
    game = chess.pgn.Game.from_board(position(record["start"], record["moves"]))
    game.headers["Result"] = record["result"]
    if record["status"] == "abandoned":
        game.headers["Termination"] = "resignation"
    text = game.accept(chess.pgn.StringExporter(headers=True, variations=False, comments=False))
    return Response(text + "\n", media_type="application/x-chess-pgn",
                    headers={"Content-Disposition": "attachment; filename=learnchess.pgn"})


@router.post("/{key}/moves")
def move(request: Request, key: str, data: GameMove):
    if data.proposal and not hmac.compare_digest(
            proposal(request.app.state.proposal_key, key, data.revision, data.move), data.proposal):
        raise GameError(409, "La proposition Stockfish a expiré.")
    return request.app.state.games.play(key, data.revision, data.move, engine=data.proposal is not None,
                                        from_ply=data.from_ply)


@router.post("/{key}/engine")
async def engine_move(request: Request, key: str, data: Revision):
    store = request.app.state.games
    record = await asyncio.to_thread(store.read, key)
    board = store.live(record, data.revision)
    if not store.engine_turn(record, board) or len(record["moves"]) >= MAX_PLIES:
        raise GameError(409, "Aucun coup Stockfish attendu.")
    try:
        move = await request.app.state.opponent.play(board, record["level"])
    except EngineUnavailable as error:
        raise GameError(503, str(error)) from error
    if not move or move not in board.legal_moves:
        raise GameError(503, "Stockfish n’a proposé aucun coup légal.")
    store.live(await asyncio.to_thread(store.read, key), data.revision)
    return {"game_id": key, "revision": data.revision, "move": move.uci(),
            "proposal": proposal(request.app.state.proposal_key, key, data.revision, move.uci())}


@router.post("/{key}/resign")
def resign(request: Request, key: str, data: Revision):
    return request.app.state.games.finish(key, data.revision, resign=True)


@router.post("/{key}/claim-draw")
def claim_draw(request: Request, key: str, data: DrawClaim):
    return request.app.state.games.finish(key, data.revision, intended=data.intended)
