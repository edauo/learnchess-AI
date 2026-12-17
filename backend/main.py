import asyncio
import os
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from time import perf_counter
from typing import Annotated, Literal
from uuid import uuid4

import chess
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .chess_analysis import board_state, position, push_legal_uci
from .coach_diagnostics import event, request_id
from .provider_status import model_used, provider_called, public_answer
from .performance import PerformanceJobs
from .move_annotation import annotate, settings as annotation_settings
from .coach_orchestrator import coach, guided_mode, normalized
from .coach_agent import CoachAgent
from .hybrid_coach import respond as hybrid_respond
from .fact_guard import validate_facts, explicit_lines
from .factual_validation import geometry
from .response_validator import SelectionRejected
from .conversational_coach import respond as converse, scoped_history, Conversation
from .game_routes import new_proposal_key, router as games_router
from .game_store import GameError, GameStore, MAX_PLIES
from .stockfish_service import EngineUnavailable, Stockfish, StockfishOpponent, engine_path
from .position_context import build_context
from .n8n_client import N8nUnavailable, configured as n8n_configured, dispatch, dispatch_background

ROOT = Path(__file__).resolve().parents[1]


async def active_coach(request, operation):
    async def disconnect():
        while (await request.receive())["type"] != "http.disconnect":
            pass

    task = asyncio.create_task(operation)
    watcher = asyncio.create_task(disconnect())
    try:
        done, _ = await asyncio.wait((task, watcher), return_when=asyncio.FIRST_COMPLETED)
        if task in done:
            return task.result()
        raise HTTPException(499, "Demande de coaching annulée.")
    finally:
        for pending in (task, watcher):
            if not pending.done():
                pending.cancel()
        await asyncio.gather(task, watcher, return_exceptions=True)


def load_config():
    env = ROOT / ".env"
    if env.is_file():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            key, separator, value = line.strip().partition("=")
            if separator and key.isidentifier():
                os.environ.setdefault(key, value.strip().strip("'\u0022"))


def create_app(engine=None, *, performance=None, games=None, opponent=None, agent_enabled=True,
               conversational_enabled=False):
    @asynccontextmanager
    async def lifespan(app):
        load_config()
        app.state.conversational = conversational_enabled and os.getenv("COACH_CONVERSATIONAL", "0") == "1"
        app.state.engine = engine if engine is not None else Stockfish(
            engine_path(), depth=int(os.getenv("STOCKFISH_DEPTH", "17")),
            seconds=float(os.getenv("STOCKFISH_SECONDS", "0.45")),
        )
        depth = int(os.getenv("PERFORMANCE_DEPTH", "15"))
        if not 1 <= depth <= 22:
            raise ValueError("PERFORMANCE_DEPTH doit être compris entre 1 et 22.")
        app.state.performance = performance if performance is not None else PerformanceJobs(
            Path(os.getenv("PERFORMANCE_DB_PATH") or ROOT / "data" / "performances.sqlite3"), engine_path(), depth,
        )
        app.state.games = games if games is not None else GameStore(
            Path(os.getenv("GAMES_DB_PATH") or ROOT / "data" / "games.sqlite3")
        )
        app.state.opponent = opponent if opponent is not None else StockfishOpponent(engine_path())
        app.state.proposal_key = new_proposal_key()
        app.state.n8n_jobs = {}
        app.state.annotation_settings = annotation_settings(
            os.getenv("MOVE_ANNOTATION_DEPTH", "15"), os.getenv("MOVE_ANNOTATION_THRESHOLDS", ""),
        )
        try:
            yield
        finally:
            await app.state.performance.close()
            await app.state.engine.close()

    app = FastAPI(title="LearnChess AI Mini", lifespan=lifespan)
    agent = CoachAgent() if agent_enabled else None

    @app.exception_handler(GameError)
    async def game_error(_request, error):
        return JSONResponse(status_code=error.status, content={"detail": str(error)})

    @app.exception_handler(sqlite3.Error)
    async def database_error(_request, _error):
        return JSONResponse(status_code=503, content={"detail": "Le stockage local est indisponible."})

    app.include_router(games_router)

    @app.post("/api/position")
    async def get_position(data: Position):
        return snapshot(data, checked_position(data))

    @app.post("/api/move")
    async def play(data: MoveRequest):
        if len(data.moves) >= MAX_PLIES:
            raise HTTPException(422, "Historique trop long. Chargez le FEN affiché pour poursuivre depuis cette position.")
        board = checked_position(data)
        try:
            if board.is_game_over():
                raise ValueError("La partie est terminée.")
            push_legal_uci(board, data.move)
        except ValueError as error:
            raise HTTPException(422, "Ce coup est illégal dans la position affichée.") from error
        return snapshot(data, board)

    @app.post("/api/analysis")
    async def analysis(data: AnalysisRequest):
        board = checked_position(data)
        try:
            result = await app.state.engine.analyse(board)
        except EngineUnavailable as error:
            raise HTTPException(503, str(error)) from error
        if data.hide_solution:
            result = {**result, "line": [], "solution_hidden": True}
        return {"revision": data.revision, "fen": board.fen(), **result}

    @app.post("/api/move-annotation")
    async def move_annotation(data: AnnotationRequest):
        board = checked_position(data)
        if data.game_id is not None:
            await asyncio.to_thread(app.state.games.context, data.game_id, len(data.moves) + 1,
                                    data.start, [*data.moves, data.move])
        try:
            move = board.parse_uci(data.move)
            if not move or board.is_game_over() or move not in board.legal_moves:
                raise ValueError
        except ValueError as error:
            raise HTTPException(422, "Ce coup est illégal dans la position à analyser.") from error
        depth, thresholds = app.state.annotation_settings
        try:
            result = await annotate(app.state.engine, board, move, depth=depth, thresholds=thresholds)
        except EngineUnavailable as error:
            raise HTTPException(503, str(error)) from error
        except ValueError as error:
            raise HTTPException(503, "Classification indisponible. Vérifiez Stockfish.") from error
        if data.game_id is not None:
            result = await asyncio.to_thread(app.state.games.save_annotation, data.game_id, len(data.moves) + 1,
                                             data.start, [*data.moves, data.move], result)
        return {"move_id": data.move_id, **result}

    @app.post("/api/performance")
    async def start_performance(data: PerformanceRequest):
        adjudication = {}
        if data.game_id is not None:
            record = await asyncio.to_thread(app.state.games.read, data.game_id)
            if record["status"] == "ongoing":
                raise HTTPException(422, "La partie doit être terminée.")
            if record["performance_id"]:
                saved = await app.state.performance.get(record["performance_id"])
                if saved and saved["status"] != "failed":
                    return saved
            board = position(record["start"], record["moves"])
            resigned = record["status"] == "abandoned"
            if not board.is_game_over():
                adjudication["declared_result"] = record["result"]
        else:
            board = checked_position(data)
            resigned = data.resigned
        if data.game_id is None and resigned == board.is_game_over():
            raise HTTPException(422, "La partie doit être terminée par les règles ou par abandon.")
        try:
            job = await app.state.performance.start(board, resigned=resigned, **adjudication)
            if data.game_id is not None:
                await asyncio.to_thread(app.state.games.link_performance, data.game_id, job["id"])
            return job
        except sqlite3.Error as error:
            raise HTTPException(503, "Sauvegarde des bilans indisponible.") from error
        except RuntimeError as error:
            raise HTTPException(429, str(error)) from error

    @app.get("/api/performance/{key}")
    async def get_performance(key: str):
        try:
            result = await app.state.performance.get(key)
        except sqlite3.Error as error:
            raise HTTPException(503, "Sauvegarde des bilans indisponible.") from error
        if not result:
            raise HTTPException(404, "Bilan introuvable. Relancez le calcul.")
        return result

    @app.post("/api/coach")
    async def ask(data: CoachRequest, request: Request):
        started = perf_counter()
        use_default = data.provider == "default"
        if use_default:
            configured_provider = os.getenv("LLM_PROVIDER", "openrouter").strip().lower()
            provider = configured_provider if configured_provider in ("openrouter", "ollama", "local") else "openrouter"
            data = data.model_copy(update={"provider": provider})
        trace = request_id.set(uuid4().hex)
        model_token = model_used.set(None)
        provider_token = provider_called.set(None)
        try:
            event("coach.request", provider_requested=data.provider, mode=data.mode, revision=data.revision)
            context = {}
            try:
                board = checked_position(data)
                if data.game_id is not None:
                    if data.ply is None or data.white != board.turn or data.last_move != (
                            board.peek().uci() if board.move_stack else None):
                        raise GameError(409, "Le contexte du coach est incohérent.")
                    game = await asyncio.to_thread(app.state.games.context, data.game_id, data.ply, data.start, data.moves)
                    context.update(historical=data.historical,
                                   player=None if game["player"] is None else game["player"] == "white")
            except (HTTPException, GameError):
                event("coach.result", outcome="invalid_position")
                raise
            conversational = app.state.conversational and agent is not None and data.provider != "local"
            history = (scoped_history(data.history, board, data.game_id) if conversational else
                       [turn.model_dump(exclude={"fen", "game_id", "ply"}) for turn in data.history
                        if turn.fen is None or turn.fen == board.fen()])
            async def baseline_request():
                followup = data.followup if len(history) == len(data.history) else ""
                if conversational:
                    answer = await converse(agent, board, data.question.strip(), data.mode, data.provider,
                                            app.state.engine, history=history, followup=followup,
                                            player=context.get("player"), profile=data.profile,
                                            game_id=data.game_id, ply=data.ply)
                else:
                    answer = await coach(board, data.question.strip(), data.mode, data.provider, app.state.engine,
                                         hint=data.hint, followup=followup, history=history, agent=agent, **context)
                return answer

            def checked_public(answer):
                verified_evidence = answer.pop("_evidence", {})
                if not answer.get("text"):
                    return public_answer(answer, data.provider)
                # Final boundary also covers the classic fallback's general
                # discussion path, which has no engine-evidence validator.
                try:
                    validate_facts(answer["text"], board, verified_evidence)
                    general = Conversation(board, data.question, data.mode, history).general
                    inferred = {f"line{i}": {"fen": start.fen(), "line": [
                        {"uci": move.uci(), "san": ""} for move in line]}
                        for i,(start,line) in enumerate(explicit_lines(answer["text"], board))}
                    geometry(answer["text"], board, {**verified_evidence, **inferred}, general=general)
                except SelectionRejected as error:
                    event("coach.final_validation", outcome="rejected", rule=error.rule)
                    answer = {**answer, "text": "Cette explication ne respecte pas les faits vérifiés. Reformulez la question pour une nouvelle vérification.",
                              "source": "repli local", "fallback_reason": error.rule,
                              "validation": {"status": "rejected", "reason": error.rule}}
                return public_answer(answer, data.provider)

            async def answer_request():
                if not use_default and data.provider != "gemini" and n8n_configured():
                    previous = None
                    last_move = board.peek().uci() if board.move_stack else None
                    if last_move:
                        previous = board.copy()
                        previous.pop()
                    cached_analysis = None
                    try:
                        cached_analysis = await app.state.engine.analyse_multi(board, count=3)
                    except EngineUnavailable:
                        pass
                    structured = build_context(board, data.question.strip(), previous, last_move, cached_analysis)
                    request_key = uuid4().hex
                    envelope = {"request_id": request_key, "game_id": data.game_id, "fen": board.fen(),
                                "revision": data.revision, "ply": data.ply, "question": data.question.strip(),
                                "provider": data.provider, "mode": data.mode, **structured}
                    try:
                        quick = await dispatch("facts", envelope)
                        if quick.get("request_id", request_key) != request_key or quick.get("fen", board.fen()) != board.fen():
                            raise N8nUnavailable("stale facts response")
                        educational = await dispatch("pedagogy", {**envelope, "deterministic_facts": quick})
                        if educational.get("accepted") is False:
                            event("n8n.workflow", workflow="pedagogy", outcome="queued_async",
                                  request_id=request_key, game_id=data.game_id, revision=data.revision)
                            # The installed prototype has no callback/result channel yet.
                            # Continue with the established synchronous coach.
                            raise N8nUnavailable("asynchronous result channel is not configured")
                        if educational.get("request_id", request_key) != request_key or educational.get("fen", board.fen()) != board.fen():
                            raise N8nUnavailable("stale pedagogy response")
                        text = educational.get("text")
                        if isinstance(text, str) and text.strip():
                            return checked_public({"text": text.strip(), "source": educational.get("source", "n8n"),
                                                   "status": "ok", "references": educational.get("references", []),
                                                   "_evidence": {}})
                    except N8nUnavailable:
                        pass
                if data.coach_mode == "hybrid" and data.conversation_id:
                    answer = await hybrid_respond(data, board, app.state.engine, baseline=baseline_request,
                                                  history=history, player=context.get("player"))
                    return checked_public(answer)
                return checked_public(await baseline_request())

            answer = await active_coach(request, answer_request())
            latency_ms = round((perf_counter() - started) * 1000)
            event("coach.result", source=answer["source"], status=answer["status"], duration_ms=latency_ms)
            answer["latency_ms"] = latency_ms
            return {"revision": data.revision, "fen": board.fen(), "game_id": data.game_id, "ply": data.ply,
                    "solution_hidden": guided_mode(normalized(data.question), data.mode), **answer}
        finally:
            provider_called.reset(provider_token)
            model_used.reset(model_token)
            request_id.reset(trace)

    app.mount("/", StaticFiles(directory=ROOT / "frontend", html=True), name="frontend")
    return app


class Position(BaseModel):
    start: str = Field(default=chess.STARTING_FEN, max_length=160)
    moves: list[str] = Field(default_factory=list, max_length=MAX_PLIES)
    revision: int = Field(default=0, ge=0)


class MoveRequest(Position):
    move: str = Field(min_length=4, max_length=5)


class AnalysisRequest(Position):
    hide_solution: bool = False
    game_id: str | None = Field(default=None, max_length=32)


class AnnotationRequest(MoveRequest):
    move_id: int = Field(ge=1)
    game_id: str | None = Field(default=None, max_length=32)


class PerformanceRequest(Position):
    resigned: bool = False
    game_id: str | None = Field(default=None, max_length=32)


class DialogueTurn(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    answer: str = Field(max_length=32768)
    fen: str | None = Field(default=None, max_length=160)
    game_id: str | None = Field(default=None, max_length=32)
    ply: int | None = Field(default=None, ge=0, le=MAX_PLIES)


class CoachRequest(Position):
    coach_mode: Literal["baseline", "hybrid"] = "baseline"
    conversation_id: str | None = Field(default=None, min_length=1, max_length=100, pattern=r"^[a-zA-Z0-9_-]+$")
    question: str = Field(min_length=1, max_length=1000, pattern=r"\S")
    mode: Literal["auto", "guided", "direct"] = "auto"
    provider: Literal["local", "ollama", "openrouter", "gemini", "default"] = "local"
    hint: int = Field(default=1, ge=1, le=3)
    followup: str = Field(default="", max_length=1000)
    history: list[DialogueTurn] = Field(default_factory=list, max_length=12)
    game_id: str | None = Field(default=None, max_length=32)
    ply: int | None = Field(default=None, ge=0, le=MAX_PLIES)
    last_move: str | None = Field(default=None, max_length=5)
    white: bool | None = None
    historical: bool = False
    profile: dict[Literal["level", "style", "goal"], Annotated[str, Field(max_length=160)]] = Field(default_factory=dict, max_length=3)


def checked_position(data):
    try:
        return position(data.start, data.moves)
    except ValueError as error:
        raise HTTPException(422, "FEN ou historique invalide. Vérifiez la position et la légalité des coups.") from error


def snapshot(data, board):
    return {"revision": data.revision, **board_state(board)}


app = create_app(conversational_enabled=True)
