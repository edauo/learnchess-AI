import asyncio
import os
import shutil
from time import perf_counter
from .coach_diagnostics import event
from collections import OrderedDict
from copy import deepcopy
from pathlib import Path

import chess
import chess.engine

from .chess_analysis import color_name, move_line


class EngineUnavailable(RuntimeError):
    pass


class StockfishOpponent:
    def __init__(self, path):
        self.path = path
        self.slot = asyncio.Lock()

    def _play(self, board, level):
        if not self.path:
            raise EngineUnavailable("Stockfish est introuvable. Renseignez STOCKFISH_PATH.")
        try:
            with chess.engine.SimpleEngine.popen_uci(self.path, timeout=5) as engine:
                engine.configure({name: value for name, value in
                                  {"Threads": 1, "Hash": 16, "Skill Level": level}.items()
                                  if name in engine.options})
                return engine.play(board, chess.engine.Limit(time=0.3)).move
        except (chess.engine.EngineError, OSError, TimeoutError, ValueError) as error:
            raise EngineUnavailable("Stockfish n’a pas pu jouer. Vérifiez le moteur et réessayez.") from error

    async def play(self, board, level):
        async with self.slot:
            job = asyncio.create_task(asyncio.to_thread(self._play, board, level))
            try:
                return await asyncio.shield(job)
            except asyncio.CancelledError:
                await asyncio.gather(job, return_exceptions=True)
                raise


def engine_path():
    bundled = Path(__file__).resolve().parents[2] / "LearnChessAI" / "engines" / "official"
    neighbor = bundled / "stockfish" / "stockfish-windows-x86-64-universal.exe"
    return os.getenv("STOCKFISH_PATH") or shutil.which("stockfish") or (str(neighbor) if neighbor.is_file() else None)


def score_data(score, white_wins=None):
    mate = score.mate()
    if mate is None:
        return {"cp": score.score(), "mate": None, "winner": None}
    winner = white_wins if mate == 0 else mate > 0
    return {"cp": None, "mate": mate, "winner": color_name(winner)}


class Stockfish:
    def __init__(self, path, *, depth=17, seconds=0.45):
        self.path = path
        self.limit = chess.engine.Limit(depth=depth, time=seconds)
        self.engine = None
        self.lock = asyncio.Lock()
        self.annotation_cache = OrderedDict()
        self.coach_cache = OrderedDict()

    def _analyse(self, board, roots, limit, annotation=False):
        if not self.path:
            raise EngineUnavailable("Stockfish est introuvable. Renseignez STOCKFISH_PATH.")
        position_key = (board.root().fen(), tuple(board.move_stack)) if roots is None else None
        key = (position_key, limit.depth)
        if annotation and position_key is not None and key in self.annotation_cache:
            self.annotation_cache.move_to_end(key)
            return self._result(board, self.annotation_cache[key])
        try:
            if self.engine is None:
                self.engine = chess.engine.SimpleEngine.popen_uci(self.path, timeout=5)
                self.engine.configure({"Threads": 1, "Hash": 32})
            info = None
            with self.engine.analysis(board, limit, root_moves=roots) as search:
                for update in search:
                    if ("pv" in update and "score" in update and not
                            (update.get("lowerbound") or update.get("upperbound"))):
                        info = update
                        if position_key is not None and update.get("depth") and update["pv"]:
                            cache_key = (position_key, update["depth"])
                            self.annotation_cache[cache_key] = update
                            self.annotation_cache.move_to_end(cache_key)
                            if len(self.annotation_cache) > 128:
                                self.annotation_cache.popitem(last=False)
            if annotation and (info is None or info.get("depth") != limit.depth):
                raise EngineUnavailable("La profondeur de classification n’a pas été atteinte dans le temps alloué.")
            if info is None:
                raise ValueError("Aucun score exact reçu")
            if not info["pv"]:
                raise ValueError("Analyse incomplète")
            return self._result(board, info)
        except (chess.engine.EngineError, OSError, TimeoutError, ValueError, KeyError) as error:
            self._close()
            raise EngineUnavailable("Stockfish n’a pas fourni d’analyse exploitable. Vérifiez le moteur et réessayez.") from error

    @staticmethod
    def _result(board, info):
        return {"line": move_line(board, info["pv"]), "score": score_data(info["score"].white()), "depth": info["depth"]}

    async def analyse(self, board, roots=None, *, depth=None):
        outcome = board.outcome()
        if outcome:
            score = chess.engine.Mate(0) if outcome.winner is not None else chess.engine.Cp(0)
            return {"line": [], "depth": None, "score": score_data(score, outcome.winner)}
        limit = self.limit if depth is None else chess.engine.Limit(depth=depth, time=self.limit.time)
        return await self._search(board, roots, limit)

    async def analyse_multi(self, board, roots=None, *, count=1):
        """Return one batch at a common completed depth and a fixed time budget."""
        if board.is_game_over():
            return [await self.analyse(board)]
        roots = sorted(roots, key=chess.Move.uci) if roots else None
        count = min(count, len(roots) if roots else board.legal_moves.count())
        limit = chess.engine.Limit(depth=min(self.limit.depth, 18), time=min(self.limit.time, 0.75))
        key = (board.root().fen(en_passant="fen"), tuple(board.move_stack),
               tuple(roots or ()), count, limit.depth, limit.time)
        async with self.lock:
            cached = self.coach_cache.get(key)
            if cached is not None:
                event("stockfish.search", cache_hit=True, count=count, depth_limit=limit.depth, time_limit=limit.time, duration_ms=0)
                self.coach_cache.move_to_end(key)
                return deepcopy(cached)
            started = perf_counter()
            work = asyncio.create_task(asyncio.to_thread(self._multi, board, roots, count, limit))
            try:
                result = await asyncio.shield(work)
            except asyncio.CancelledError:
                await asyncio.gather(work, return_exceptions=True)
                raise
            event("stockfish.search", cache_hit=False, count=count, depth_limit=limit.depth, time_limit=limit.time,
                  duration_ms=round((perf_counter()-started)*1000))
            self.coach_cache[key] = result
            if len(self.coach_cache) > 128:
                self.coach_cache.popitem(last=False)
            return deepcopy(result)

    def _multi(self, board, roots, count, limit):
        if count == 1:
            return [self._analyse(board, roots, limit)]
        if not self.path:
            raise EngineUnavailable("Stockfish est introuvable.")
        try:
            if self.engine is None:
                self.engine = chess.engine.SimpleEngine.popen_uci(self.path, timeout=5)
                self.engine.configure({"Threads": 1, "Hash": 32})
            depths = {}
            with self.engine.analysis(board, limit, root_moves=roots, multipv=count) as search:
                for update in search:
                    if (update.get("pv") and "score" in update and "depth" in update
                            and not (update.get("lowerbound") or update.get("upperbound"))):
                        depths.setdefault(update["depth"], {})[update["multipv"]] = update
            for depth in sorted(depths, reverse=True):
                batch = depths[depth]
                if all(rank in batch for rank in range(1, count + 1)):
                    return [self._result(board, batch[rank]) for rank in range(1, count + 1)]
            raise ValueError("Aucune profondeur MultiPV commune.")
        except (chess.engine.EngineError, OSError, TimeoutError, ValueError, KeyError) as error:
            self._close()
            raise EngineUnavailable("Stockfish n’a pas fourni de recherche MultiPV complète.") from error

    async def analyse_for_annotation(self, board, *, depth, roots=None):
        return await self._search(board, roots, chess.engine.Limit(depth=depth, time=3), annotation=True)

    async def _search(self, board, roots, limit, *, annotation=False):
        async with self.lock:
            work = asyncio.create_task(asyncio.to_thread(self._analyse, board, roots, limit, annotation))
            try:
                return await asyncio.shield(work)
            except asyncio.CancelledError:
                # The worker still owns the UCI process until this search ends.
                await asyncio.gather(work, return_exceptions=True)
                raise

    def _close(self):
        if self.engine is not None:
            self.engine.close()
            self.engine = None

    async def close(self):
        async with self.lock:
            await asyncio.to_thread(self._close)
