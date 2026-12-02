import sqlite3
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import chess
import chess.engine
from fastapi.testclient import TestClient

from backend.main import create_app
from backend.performance import PerformanceJobs, analyse_game, centipawn_loss, estimate_elo, summarize
from backend.stockfish_service import Stockfish, engine_path

FOOLS_MATE = ["f2f3", "e7e5", "g2g4", "d8h4"]
SCHOLARS_MATE = ["e2e4", "e7e5", "f1c4", "b8c6", "d1h5", "g8f6", "h5f7"]


class PerformanceMathTest(unittest.TestCase):
    def test_formula_thresholds_and_empty_side(self):
        result = summarize([0, 49, 50, 99, 100, 199, 200, 350, None])
        self.assertEqual(result["analyzed"], 8)
        self.assertEqual(result["mate_cases"], 1)
        self.assertEqual(result["acpl"], 130.88)
        self.assertEqual(result["accuracy"], 40.76)
        self.assertEqual((result["inaccuracies"], result["errors"], result["blunders"]), (2, 2, 2))
        self.assertEqual(summarize([])["elo"], None)
        self.assertEqual(summarize([None])["accuracy"], None)
        self.assertEqual(summarize([0])["elo"], 2000)
        self.assertEqual(estimate_elo(0, 300, 4), 400)
        self.assertEqual(estimate_elo(200, 0, 0), 3000)

    def test_perspective_and_mate(self):
        cp = lambda value: chess.engine.PovScore(chess.engine.Cp(value), chess.WHITE)
        mate = chess.engine.PovScore(chess.engine.Mate(2), chess.WHITE)
        terminal = chess.engine.PovScore(chess.engine.Mate(0), chess.WHITE)
        self.assertEqual(centipawn_loss(cp(-100), cp(80), chess.BLACK), 180)
        self.assertEqual(centipawn_loss(cp(-100), cp(80), chess.WHITE), 0)
        self.assertIsNone(centipawn_loss(cp(50), mate, chess.WHITE))
        self.assertIsNone(centipawn_loss(mate, terminal, chess.BLACK))


class PerformanceApiTest(unittest.TestCase):
    def setUp(self):
        self.directory = self.enterContext(tempfile.TemporaryDirectory(dir=Path.cwd()))
        self.database = Path(self.directory) / "results.sqlite3"

    def client(self, path=None, depth=4):
        return TestClient(create_app(Stockfish(None), performance=PerformanceJobs(self.database, path, depth)))

    def submit(self, client, **payload):
        response = client.post("/api/performance", json=payload)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def wait_for_result(self, client, job):
        for _ in range(200):
            job = client.get("/api/performance/" + job["id"]).json()
            if job["status"] in ("completed", "failed"):
                return job
            time.sleep(0.025)
        self.fail("Le bilan ne s’est pas terminé.")

    def test_unavailable_and_abandon_without_moves(self):
        with self.client() as client:
            unfinished = client.post("/api/performance", json={"moves": ["e2e4"]})
            self.assertEqual(unfinished.status_code, 422)
            failed = self.wait_for_result(client, self.submit(client, moves=FOOLS_MATE))
            self.assertEqual(failed["status"], "failed")
            self.assertNotIn("result", failed)
            empty = self.wait_for_result(client, self.submit(client, resigned=True))
            self.assertEqual(empty["status"], "completed")
            self.assertIsNone(empty["result"]["white"]["elo"])
            self.assertIsNone(empty["result"]["black"]["elo"])

    @unittest.skipUnless(engine_path(), "Stockfish requis")
    def test_actual_completed_game_cache_and_resignation(self):
        path = engine_path()
        with self.client(path) as client:
            first = self.wait_for_result(client, self.submit(client, moves=SCHOLARS_MATE))
            self.assertEqual(first["status"], "completed", first)
            self.assertEqual(first["progress"], len(SCHOLARS_MATE))
            self.assertGreater(first["result"]["white"]["mate_cases"], 0)
            self.assertIsNotNone(first["result"]["white"]["elo"])
            self.assertIsNotNone(first["result"]["black"]["elo"])
            short = self.wait_for_result(client, self.submit(client, moves=["e2e4"], resigned=True))
            self.assertEqual(short["status"], "completed", short)
            self.assertIsNotNone(short["result"]["white"]["elo"])
            self.assertIsNone(short["result"]["black"]["elo"])
        with self.client(path) as reopened, patch("backend.performance.analyse_game") as calculate:
            self.assertEqual(self.submit(reopened, moves=SCHOLARS_MATE), first)
            self.assertEqual(reopened.get("/api/performance/" + first["id"]).json(), first)
            calculate.assert_not_called()
        with closing(sqlite3.connect(self.database)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM performances").fetchone()[0], 2)

    @unittest.skipUnless(engine_path(), "Stockfish requis")
    def test_same_parameters_reproduce_result_without_cache(self):
        board = chess.Board()
        for uci in FOOLS_MATE:
            board.push_uci(uci)
        progress = []
        first = analyse_game(board, engine_path(), 4, progress.append)
        second = analyse_game(board, engine_path(), 4, lambda _: None)
        self.assertEqual(progress, [1, 2, 3, 4])
        self.assertEqual(first, second)
