import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from uuid import uuid4

import chess

from .chess_analysis import board_state, move_line, position

MAX_PLIES = 600


class GameError(Exception):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)


def timestamp():
    return datetime.now(timezone.utc).isoformat()


class GameStore:
    def __init__(self, path):
        self.path = path

    @contextmanager
    def connection(self, *, write=False):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("""CREATE TABLE IF NOT EXISTS games (
                id TEXT PRIMARY KEY, created TEXT NOT NULL, updated TEXT NOT NULL,
                start TEXT NOT NULL, moves TEXT NOT NULL, mode TEXT NOT NULL,
                player TEXT, level INTEGER, status TEXT NOT NULL, result TEXT NOT NULL,
                termination TEXT, revision INTEGER NOT NULL, imported INTEGER NOT NULL,
                performance_id TEXT
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS game_annotations (
                game_id TEXT NOT NULL REFERENCES games(id), ply INTEGER NOT NULL,
                annotation TEXT NOT NULL, PRIMARY KEY (game_id, ply)
            )""")
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db

    @staticmethod
    def record(db, key):
        row = db.execute("SELECT * FROM games WHERE id=?", (key,)).fetchone()
        if row is None:
            raise GameError(404, "Partie introuvable.")
        return {**dict(row), "moves": json.loads(row["moves"]), "imported": bool(row["imported"])}

    @staticmethod
    def insert(db, board, *, mode="local", player=None, level=None,
               imported=False, result="*", termination=None):
        outcome = board.outcome()
        if outcome:
            result, termination = outcome.result(), outcome.termination.name
        status = "abandoned" if termination == "RESIGNATION" else "finished" if result != "*" else "ongoing"
        key = uuid4().hex
        now = timestamp()
        db.execute("""INSERT INTO games
            (id, created, updated, start, moves, mode, player, level, status, result, termination, revision, imported)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)""",
                   (key, now, now, board.root().fen(), json.dumps([move.uci() for move in board.move_stack]),
                    mode, player, level, status, result, termination, imported))
        return key

    @staticmethod
    def view(db, record, ply=None):
        moves = record["moves"]
        if ply is None:
            ply = len(moves)
        if not 0 <= ply <= len(moves):
            raise GameError(422, "Ce demi-coup n’existe pas dans la partie.")
        full = position(record["start"], moves)
        line = move_line(full.root(), full.move_stack)
        replay = full.root()
        for entry, move in zip(line, full.move_stack):
            entry["before"] = replay.fen()
            replay.push(move)
            entry["after"] = replay.fen()
        board = full.copy()
        while len(board.move_stack) > ply:
            board.pop()
        state = board_state(board)
        annotations = db.execute("SELECT ply, annotation FROM game_annotations WHERE game_id=?", (record["id"],))
        if ply == len(moves) and record["status"] != "ongoing":
            state.update(legal=[], outcome=record["termination"] or "DECLARED_RESULT",
                         winner={"1-0": "Blancs", "0-1": "Noirs"}.get(record["result"]))
        return {
            **state, "game": record, "ply": ply, "timeline": line,
            "annotations": {row["ply"]: json.loads(row["annotation"]) for row in annotations},
            "can_claim_draw": bool(state["legal"] and record["status"] == "ongoing"
                                   and ply == len(moves) and board.can_claim_draw()),
            "draw_claim_now": board.is_repetition(3) or board.is_fifty_moves(),
        }

    def create(self, board, **settings):
        with self.connection(write=True) as db:
            return self.view(db, self.record(db, self.insert(db, board, **settings)))

    def list(self, limit, offset):
        with self.connection() as db:
            rows = db.execute("""SELECT id, created, updated, mode, player, level, status, result, imported,
                (SELECT COUNT(*) FROM game_annotations WHERE game_id=games.id) AS annotated,
                performance_id FROM games ORDER BY updated DESC, id LIMIT ? OFFSET ?""", (limit, offset))
            return {"items": [dict(row) for row in rows], "total": db.execute("SELECT COUNT(*) FROM games").fetchone()[0]}

    def get(self, key, ply=None):
        with self.connection() as db:
            return self.view(db, self.record(db, key), ply)

    def read(self, key):
        with self.connection() as db:
            return self.record(db, key)

    @staticmethod
    def live(record, revision):
        if record["revision"] != revision:
            raise GameError(409, "La partie a changé. Rechargez-la pour continuer.")
        if record["status"] != "ongoing" or record["imported"]:
            raise GameError(409, "Cette partie est en consultation uniquement.")
        return position(record["start"], record["moves"])

    @staticmethod
    def engine_turn(record, board):
        return record["mode"] == "engine" and board.turn != (record["player"] == "white")

    def play(self, key, revision, uci, *, engine=False, from_ply=None):
        with self.connection(write=True) as db:
            record = self.record(db, key)
            board = self.live(record, revision)
            if from_ply is not None and from_ply != len(record["moves"]):
                if engine or record["mode"] != "local" or not 0 <= from_ply < len(record["moves"]):
                    raise GameError(409, "Revenez au dernier coup pour continuer.")
                board = position(record["start"], record["moves"][:from_ply])
                fork = self.insert(db, board)
                db.execute("""INSERT INTO game_annotations SELECT ?, ply, annotation FROM game_annotations
                    WHERE game_id=? AND ply<=?""", (fork, key, from_ply))
                key = fork
                record = self.record(db, key)
            if self.engine_turn(record, board) != engine:
                raise GameError(409, "Ce n’est pas au tour de ce joueur.")
            if len(board.move_stack) >= MAX_PLIES:
                raise GameError(422, "Historique trop long. Exportez la partie ou chargez son FEN dans une nouvelle partie.")
            try:
                move = board.parse_uci(uci)
                if not move:
                    raise ValueError
                board.push(move)
            except ValueError as error:
                raise GameError(422, "Ce coup est illégal dans la position sauvegardée.") from error
            outcome = board.outcome()
            db.execute("""UPDATE games SET moves=?, status=?, result=?, termination=?,
                revision=revision+1, updated=? WHERE id=?""",
                       (json.dumps([step.uci() for step in board.move_stack]),
                        "finished" if outcome else "ongoing", outcome.result() if outcome else "*",
                        outcome.termination.name if outcome else None, timestamp(), key))
            return self.view(db, self.record(db, key))

    def finish(self, key, revision, *, resign=False, intended=None):
        with self.connection(write=True) as db:
            record = self.record(db, key)
            board = self.live(record, revision)
            if resign:
                white = record["player"] == "white" if record["mode"] == "engine" else board.turn
                status, result, termination = "abandoned", "0-1" if white else "1-0", "RESIGNATION"
            else:
                if self.engine_turn(record, board):
                    raise GameError(409, "La nulle doit être réclamée à votre tour.")
                if intended is not None:
                    try:
                        move = board.parse_uci(intended)
                        if not move:
                            raise ValueError
                        board.push(move)
                    except ValueError as error:
                        raise GameError(422, "Le coup annoncé est illégal.") from error
                if board.is_fifty_moves():
                    termination = "FIFTY_MOVES"
                elif board.is_repetition(3):
                    termination = "THREEFOLD_REPETITION"
                else:
                    raise GameError(422, "Les conditions de nulle ne sont pas réunies.")
                status, result = "finished", "1/2-1/2"
            db.execute("""UPDATE games SET status=?, result=?, termination=?, revision=revision+1, updated=?
                WHERE id=?""", (status, result, termination, timestamp(), key))
            return self.view(db, self.record(db, key))

    def context(self, key, ply, start, moves):
        record = self.read(key)
        if (ply != len(moves) or ply > len(record["moves"]) or
                start != record["start"] or moves != record["moves"][:ply]):
            raise GameError(409, "Le contexte ne correspond pas à la partie sauvegardée.")
        return record

    def save_annotation(self, key, ply, start, moves, annotation):
        self.context(key, ply, start, moves)
        with self.connection(write=True) as db:
            db.execute("""INSERT OR IGNORE INTO game_annotations (game_id, ply, annotation)
                VALUES (?, ?, ?)""", (key, ply, json.dumps(annotation)))
            row = db.execute("SELECT annotation FROM game_annotations WHERE game_id=? AND ply=?", (key, ply))
            return json.loads(row.fetchone()[0])

    def link_performance(self, key, job_id):
        with self.connection(write=True) as db:
            db.execute("UPDATE games SET performance_id=? WHERE id=?", (job_id, key))
