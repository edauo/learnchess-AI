import unittest
from unittest.mock import AsyncMock, patch

import chess
from fastapi.testclient import TestClient

from backend.main import create_app
from backend.move_annotation import BRILLIANT, CATEGORIES, LIMITS, annotate, classify, settings
from backend.stockfish_service import Stockfish, engine_path
from test_prototype import fixture


class AnnotationRules(unittest.IsolatedAsyncioTestCase):
    def test_palette_thresholds_and_scores(self):
        edges = ((0, 10), (11, 25), (26, 50), (51, 75), (76, 125), (126, 200), (201, 1200))
        expected = (
            ("!", "#2ECC71", 1), ("★", "#7CB342", 0.5), ("✓", "#3498DB", 0.2),
            ("=", "#95A5A6", 0), ("?!", "#F1C40F", -0.5), ("?", "#E67E22", -1), ("??", "#E74C3C", -2),
        )
        for limits, style in zip(edges, expected):
            for loss in limits:
                self.assertEqual(classify(loss)[2:], style)
        self.assertEqual(classify(0, brilliant=True)[2:], ("!!", "#1ABC9C", 2))
        self.assertEqual(settings("15", "")[1], LIMITS)
        self.assertEqual(classify(11, settings("6", "11,25,50,75,125,200")[1]), CATEGORIES[0])
        with self.assertRaises(ValueError):
            settings("15", "1,1,2,3,4,5")

    async def test_sacrifice_must_be_taken_and_non_forced(self):
        board = chess.Board("4k3/8/8/2b5/8/8/8/R3K3 w - - 0 1")
        move = chess.Move.from_uci("a1a3")
        engine = AsyncMock()
        engine.analyse_for_annotation.return_value = fixture(board, ["a1a3", "c5a3", "e1f1", "e8f8", "f1g1"], 30)
        result = await annotate(engine, board, move, depth=14, thresholds=LIMITS)
        self.assertEqual(result["kind"], BRILLIANT[0])
        self.assertEqual(engine.analyse_for_annotation.await_count, 1)
        engine.analyse_for_annotation.return_value = fixture(board, ["a1a3", "e8f8"], 30)
        result = await annotate(engine, board, move, depth=14, thresholds=LIMITS)
        self.assertEqual(result["kind"], "excellent")

    async def test_black_perspective_and_mate_loss(self):
        board = chess.Board()
        board.push_san("e4")
        move = chess.Move.from_uci("d7d5")
        engine = AsyncMock()
        best = fixture(board, ["e7e5"], 10)
        played = fixture(board, ["d7d5"], 140)
        engine.analyse_for_annotation.side_effect = [best, played]
        result = await annotate(engine, board, move, depth=14, thresholds=LIMITS)
        self.assertEqual(result["cpl"], 130)
        self.assertEqual(result["kind"], "mistake")
        played["score"] = {"cp": None, "mate": 2, "winner": "Blancs"}
        engine.analyse_for_annotation.side_effect = [best, played]
        result = await annotate(engine, board, move, depth=14, thresholds=LIMITS)
        self.assertEqual(result["kind"], "blunder")
        self.assertIsNone(result["cpl"])


class AnnotationApi(unittest.TestCase):
    @unittest.skipUnless(engine_path(), "Stockfish requis")
    def test_real_engine_mate_and_shared_live_cache(self):
        engine = Stockfish(engine_path(), depth=4)
        with patch.dict("os.environ", {"MOVE_ANNOTATION_DEPTH": "4"}), TestClient(create_app(engine)) as client:
            live = client.post("/api/analysis", json={})
            self.assertEqual(live.status_code, 200)
            self.assertIsNotNone(engine.engine)
            self.assertIn(((chess.STARTING_FEN, ()), 4), engine.annotation_cache)
            original_engine = engine.engine
            with patch.object(engine.engine, "analysis", side_effect=AssertionError("résultat déjà disponible")):
                cached = client.post("/api/move-annotation", json={
                    "move": live.json()["line"][0]["uci"], "move_id": 11,
                })
            self.assertEqual(cached.status_code, 200, cached.text)
            self.assertEqual(cached.json()["cpl"], 0)
            board = chess.Board("7k/8/5KQ1/8/8/8/8/8 w - - 0 1")
            response = client.post("/api/move-annotation", json={"start": board.fen(), "move": "g6g7", "move_id": 12})
            self.assertEqual(response.status_code, 200, response.text)
            data = response.json()
            self.assertEqual(data["move_id"], 12)
            self.assertEqual(data["fen_before"], board.fen())
            self.assertEqual(data["move"]["san"], "Qg7#")
            self.assertIsNone(data["cpl"])
            self.assertEqual(data["kind"], "excellent")
            self.assertIs(engine.engine, original_engine)

    @unittest.skipUnless(engine_path(), "Stockfish requis")
    def test_special_moves(self):
        entries = (
            ("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1", "e5d6", "exd6"),
            ("4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1", "e1g1", "O-O"),
            ("4k3/P7/8/8/8/8/8/4K3 w - - 0 1", "a7a8q", "a8=Q+"),
        )
        with patch.dict("os.environ", {"MOVE_ANNOTATION_DEPTH": "4"}), TestClient(
                create_app(Stockfish(engine_path()))) as client:
            for fen, move, san in entries:
                with self.subTest(san=san):
                    response = client.post("/api/move-annotation", json={"start": fen, "move": move, "move_id": 1})
                    self.assertEqual(response.status_code, 200, response.text)
                    self.assertEqual(response.json()["move"]["san"], san)

    def test_illegal_and_missing_engine(self):
        with TestClient(create_app(Stockfish(None))) as client:
            self.assertEqual(client.post("/api/move-annotation", json={"move": "e2e5", "move_id": 1}).status_code, 422)
            self.assertEqual(client.post("/api/move-annotation", json={"move": "0000", "move_id": 1}).status_code, 422)
            self.assertEqual(client.post("/api/move-annotation", json={"move": "e2e4", "move_id": 1}).status_code, 503)
