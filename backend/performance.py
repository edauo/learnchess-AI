import asyncio
import hashlib
import json
import math
import sqlite3
from contextlib import closing
from pathlib import Path

import chess
import chess.engine

from .stockfish_service import EngineUnavailable

VERSION = 1


def estimate_elo(accuracy, acpl, blunders):
    raw = 400 + 16 * accuracy - 4 * acpl - 60 * blunders
    return math.floor(max(400, min(3000, raw)) + 0.5)


def centipawn_loss(before, after, mover):
    optimal = before.pov(mover).score()
    actual = after.pov(mover).score()
    if optimal is None or actual is None:
        return None
    return max(0, optimal - actual)


def summarize(losses):
    numeric = [loss for loss in losses if loss is not None]
    count = len(numeric)
    acpl = sum(numeric) / count if count else None
    accuracy = sum(100 * math.exp(-loss / 100) for loss in numeric) / count if count else None
    blunders = sum(loss >= 200 for loss in numeric)
    return {
        "analyzed": count, "mate_cases": len(losses) - count,
        "acpl": round(acpl, 2) if count else None, "accuracy": round(accuracy, 2) if count else None,
        "elo": estimate_elo(accuracy, acpl, blunders) if count else None,
        "inaccuracies": sum(50 <= loss < 100 for loss in numeric),
        "errors": sum(100 <= loss < 200 for loss in numeric), "blunders": blunders,
    }


def analyse_game(snapshot, path, depth, progress):
    if not snapshot.move_stack:
        return {"white": summarize([]), "black": summarize([])}
    if not path:
        raise EngineUnavailable("Stockfish est introuvable.")
    limit = chess.engine.Limit(depth=depth)
    losses = {chess.WHITE: [], chess.BLACK: []}
    board = snapshot.root()
    with chess.engine.SimpleEngine.popen_uci(path, timeout=30) as engine:
        engine.configure({"Threads": 1, "Hash": 32})

        def evaluate():
            outcome = board.outcome()
            if outcome:
                score = chess.engine.Cp(0) if outcome.winner is None else chess.engine.Mate(0)
                pov = board.turn if outcome.winner is None else not outcome.winner
                return chess.engine.PovScore(score, pov)
            # Start each search with a clean transposition table.
            info = engine.analyse(board, limit, game=object())
            pv = info.get("pv")
            if (not pv or pv[0] not in board.legal_moves or info.get("depth", 0) < depth
                    or info.get("lowerbound") or info.get("upperbound")):
                raise EngineUnavailable("Stockfish n’a pas fourni une évaluation complète.")
            return info["score"]

        current = evaluate()
        for index, move in enumerate(snapshot.move_stack, 1):
            mover = board.turn
            board.push(move)
            after = evaluate()
            losses[mover].append(centipawn_loss(current, after, mover))
            current = after
            progress(index)
    return {"white": summarize(losses[chess.WHITE]), "black": summarize(losses[chess.BLACK])}


class PerformanceJobs:
    def __init__(self, database, path, depth):
        self.database = database
        self.path = path
        self.depth = depth
        self.active = {}
        self.failures = {}
        self.lock = asyncio.Lock()
        self.slot = asyncio.Semaphore(1)

    def connection(self):
        self.database.parent.mkdir(parents=True, exist_ok=True)
        return sqlite3.connect(self.database)

    def read(self, key):
        with closing(self.connection()) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS performances (
                id TEXT PRIMARY KEY, game TEXT NOT NULL, result TEXT NOT NULL
            )""")
            row = db.execute("SELECT result FROM performances WHERE id=?", (key,)).fetchone()
            return json.loads(row[0]) if row else None

    def save(self, key, game, result):
        with closing(self.connection()) as db, db:
            db.execute("INSERT OR IGNORE INTO performances VALUES (?, ?, ?)",
                       (key, json.dumps(game), json.dumps(result)))

    async def start(self, board, *, resigned, declared_result=None):
        engine = Path(self.path).resolve() if self.path else None
        try:
            stat = engine.stat() if engine else None
        except OSError:
            stat = None
        settings = [VERSION, self.depth, str(engine), stat.st_size if stat else None, stat.st_mtime_ns if stat else None]
        game = {"start": board.root().fen(), "moves": [move.uci() for move in board.move_stack],
                "resigned": resigned,
                "result": declared_result or (("0-1" if board.turn else "1-0") if resigned else board.result())}
        key = hashlib.sha256(json.dumps([game, settings]).encode()).hexdigest()
        async with self.lock:
            if key in self.active:
                return self.active[key][0].copy()
            existing = await asyncio.to_thread(self.read, key)
            if existing:
                return existing
            if len(self.active) >= 3:
                raise RuntimeError("Trois bilans sont déjà en attente ou en cours. Réessayez dans un instant.")
            self.failures.pop(key, None)
            job = {"id": key, "depth": self.depth, "progress": 0, "total": len(game["moves"]), "status": "queued"}
            self.active[key] = (job, asyncio.create_task(self.work(key, job, board, game)))
            return job.copy()

    async def work(self, key, job, board, game):
        loop = asyncio.get_running_loop()
        try:
            async with self.slot:
                job["status"] = "running"
                result = await asyncio.to_thread(
                    analyse_game, board, self.path, self.depth,
                    lambda progress: loop.call_soon_threadsafe(job.update, {"progress": progress}),
                )
                completed = {**job, "status": "completed", "progress": job["total"], "result": result}
                await asyncio.to_thread(self.save, key, game, completed)
        except (EngineUnavailable, OSError, chess.engine.EngineError, TimeoutError, KeyError, ValueError, sqlite3.Error):
            if len(self.failures) >= 20:
                self.failures.pop(next(iter(self.failures)))
            self.failures[key] = {**job, "status": "failed",
                                  "error": "Bilan impossible. Vérifiez Stockfish et relancez le calcul."}
        finally:
            self.active.pop(key)

    async def get(self, key):
        active = self.active.get(key)
        if active:
            return active[0].copy()
        return self.failures.get(key) or await asyncio.to_thread(self.read, key)

    async def close(self):
        await asyncio.gather(*(task for _, task in self.active.values()))
