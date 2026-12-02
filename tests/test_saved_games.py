import asyncio
import io
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import chess
import chess.pgn
from fastapi.testclient import TestClient

from backend.chess_analysis import move_line
from backend.game_store import GameStore
from backend.main import create_app
from backend.performance import PerformanceJobs
from backend.stockfish_service import Stockfish, StockfishOpponent, engine_path

MATE = "7k/8/5KQ1/8/8/8/8/8 w - - 0 1"
PGN = "1. e4 e5 2. Nf3 Nc6 3. g3 Nf6 4. Nh4 Be7 5. Bg2 *"


class SavedGameTest(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.opponent = AsyncMock()
        self.opponent.play.side_effect = lambda board, level: next(iter(board.legal_moves))
        self.client = self.enterContext(self.new_client())

    def new_client(self, engine=None):
        return TestClient(create_app(
            engine or Stockfish(None), games=GameStore(self.directory / "games.sqlite3"),
            opponent=self.opponent, performance=PerformanceJobs(self.directory / "performance.sqlite3", None, 15),
        ))

    def create(self, **data):
        response = self.client.post("/api/games", json=data)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def post(self, state, operation, **data):
        game = state["game"]
        return self.client.post("/api/games/" + game["id"] + "/" + operation,
                                json={"revision": game["revision"], **data})

    def play(self, state, move):
        response = self.post(state, "moves", move=move)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def get(self, state, **params):
        return self.client.get("/api/games/" + state["game"]["id"], params=params).json()

    def test_levels_sides_and_only_one_commit(self):
        for color, level in [("black", 0), ("white", 10), ("black", 20)]:
            state = self.create(mode="engine", player=color, level=level)
            self.assertEqual(state["game"]["player"], color)
            self.assertEqual(state["game"]["level"], level)
            if color == "white":
                self.assertEqual(self.post(state, "engine").status_code, 409)
                state = self.play(state, "e2e4")
            self.assertEqual(self.post(state, "moves", move=state["legal"][0]).status_code, 409)
            reply = self.post(state, "engine")
            self.assertEqual(reply.status_code, 200, reply.text)
            reply = reply.json()
            self.assertEqual(self.opponent.play.call_args.args[0].fen(), state["fen"])
            self.assertEqual(self.opponent.play.call_args.args[1], level)
            self.assertEqual(self.get(state)["ply"], state["ply"])
            data = {"move": reply["move"], "proposal": reply["proposal"]}
            self.assertEqual(self.post(state, "moves", **data).status_code, 200)
            self.assertEqual(self.post(state, "moves", **data).status_code, 409)
        self.assertEqual(self.client.post("/api/games", json={"mode": "engine", "level": 21}).status_code, 422)

    def test_proposal_from_abandoned_game_cannot_touch_replacement(self):
        old = self.create(mode="engine", player="black")
        proposal = self.post(old, "engine").json()
        abandoned = self.post(old, "resign").json()
        new = self.create(mode="engine", player="black")
        self.assertEqual(abandoned["game"]["status"], "abandoned")
        self.assertEqual(abandoned["game"]["result"], "1-0")
        body = {"move": proposal["move"], "proposal": proposal["proposal"]}
        self.assertEqual(self.post(old, "moves", **body).status_code, 409)
        self.assertEqual(self.post(new, "moves", **body).status_code, 409)
        self.assertEqual(self.get(new)["ply"], 0)

    def test_abandon_while_engine_is_thinking_invalidates_its_proposal(self):
        started = threading.Event()
        release = threading.Event()

        async def slow_play(board, _):
            started.set()
            if not await asyncio.to_thread(release.wait, 5):
                raise AssertionError("Le moteur simulé n’a pas été libéré.")
            return next(iter(board.legal_moves))

        self.opponent.play.side_effect = slow_play
        state = self.create(mode="engine", player="black")
        with ThreadPoolExecutor(max_workers=1) as worker:
            reply = worker.submit(self.post, state, "engine")
            try:
                self.assertTrue(started.wait(5))
                self.assertEqual(self.post(state, "resign").status_code, 200)
            finally:
                release.set()
            self.assertEqual(reply.result(timeout=5).status_code, 409)
        self.assertEqual(self.get(state)["game"]["moves"], [])

    def test_mate_and_other_special_moves(self):
        cases = [
            (MATE, "g6g7", "Qg7#", "CHECKMATE"),
            ("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1g1", "O-O", None),
            ("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1", "e5d6", "exd6", None),
            ("7k/P7/8/8/8/8/8/7K w - - 0 1", "a7a8n", "a8=N", "INSUFFICIENT_MATERIAL"),
        ]
        for fen, uci, san, outcome in cases:
            state = self.play(self.create(start=fen), uci)
            self.assertEqual(state["history"][0]["san"], san)
            self.assertEqual(state["outcome"], outcome)
        stale = self.create(start="7k/5K2/6Q1/8/8/8/8/8 b - - 0 1")
        self.assertEqual(stale["outcome"], "STALEMATE")

    def test_draw_can_be_claimed_with_an_intended_legal_move(self):
        state = self.create()
        self.assertEqual(self.post(state, "claim-draw").status_code, 422)
        for move in ("g1f3", "g8f6", "f3g1", "f6g8", "g1f3", "g8f6", "f3g1"):
            state = self.play(state, move)
        self.assertTrue(state["can_claim_draw"])
        self.assertFalse(state["draw_claim_now"])
        drawn = self.post(state, "claim-draw", intended="f6g8").json()
        self.assertEqual(drawn["game"]["result"], "1/2-1/2")
        self.assertEqual(drawn["outcome"], "THREEFOLD_REPETITION")
        self.assertEqual(drawn["ply"], 7)
        fifty = self.create(start="8/7k/8/8/8/8/R7/K7 w - - 100 54")
        self.assertEqual(self.post(fifty, "claim-draw").json()["outcome"], "FIFTY_MOVES")
        automatic = self.create(start="8/7k/8/8/8/8/R7/K7 w - - 149 75")
        self.assertEqual(self.play(automatic, "a2a3")["outcome"], "SEVENTYFIVE_MOVES")

    def test_saved_annotation_and_recovery_in_a_new_app(self):
        state = self.play(self.create(), "e2e4")
        item = state["timeline"][0]
        annotation = {"kind": "best", "move": state["history"][0], "fen_before": item["before"], "fen_after": item["after"]}
        data = {"game_id": state["game"]["id"], "start": state["start"], "moves": [], "move_id": 1, "move": "e2e4"}
        with patch("backend.main.annotate", new=AsyncMock(return_value=annotation)):
            self.assertEqual(self.client.post("/api/move-annotation", json=data).status_code, 200)
            self.assertEqual(self.client.post("/api/move-annotation", json={**data, "move": "d2d4"}).status_code, 409)
        with self.new_client() as fresh:
            saved = fresh.get("/api/games/" + state["game"]["id"]).json()
            self.assertEqual(saved["fen"], state["fen"])
            self.assertEqual(saved["annotations"], {"1": annotation})
            self.assertEqual(fresh.get("/api/games").json()["items"][0]["annotated"], 1)
            response = fresh.post("/api/games/" + state["game"]["id"] + "/moves",
                                  json={"revision": saved["game"]["revision"], "move": "e7e5"})
            self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.get(state)["game"]["moves"], ["e2e4", "e7e5"])

    def test_local_alternative_is_a_different_saved_game(self):
        state = self.play(self.create(), "e2e4")
        alternative = self.post(state, "moves", move="d2d4", from_ply=0).json()
        self.assertNotEqual(alternative["game"]["id"], state["game"]["id"])
        self.assertEqual(alternative["game"]["moves"], ["d2d4"])
        self.assertEqual(self.get(state)["game"]["moves"], ["e2e4"])

    def test_pgn_roundtrip_with_declared_result(self):
        old = self.create()
        abandoned = self.post(self.play(old, "e2e4"), "resign").json()
        exported = self.client.get("/api/games/" + abandoned["game"]["id"] + "/pgn")
        parsed = chess.pgn.read_game(io.StringIO(exported.text))
        self.assertEqual(parsed.headers["Result"], "1-0")
        self.assertEqual([move.uci() for move in parsed.mainline_moves()], ["e2e4"])
        imported = self.client.post("/api/games/import", json={"pgn": exported.text})
        self.assertEqual(imported.status_code, 201, imported.text)
        state = imported.json()
        self.assertTrue(state["game"]["imported"])
        self.assertEqual(state["game"]["status"], "abandoned")
        self.assertEqual(self.post(state, "moves", move="e7e5").status_code, 409)
        self.assertEqual(self.client.post("/api/games/import", json={"pgn": "invalid"}).status_code, 422)
        custom = self.play(self.create(start=MATE), "g6g7")
        custom_pgn = self.client.get("/api/games/" + custom["game"]["id"] + "/pgn").text
        restored = self.client.post("/api/games/import", json={"pgn": custom_pgn}).json()
        self.assertEqual((restored["start"], restored["fen"]), (MATE, custom["fen"]))

    def test_completed_metrics_are_available_after_restart(self):
        state = self.post(self.create(), "resign").json()
        key = state["game"]["id"]
        initial = self.client.post("/api/performance", json={"game_id": key}).json()
        self.assertEqual(initial["total"], 0)
        for _ in range(25):
            job = self.client.get("/api/performance/" + initial["id"]).json()
            if job["status"] == "completed":
                break
        self.assertEqual(job["status"], "completed")
        with self.new_client() as fresh:
            self.assertEqual(fresh.post("/api/performance", json={"game_id": key}).json(), job)

    def test_review_prefix_and_named_historical_questions(self):
        complete = self.client.post("/api/games/import", json={"pgn": PGN}).json()
        historical = self.get(complete, ply=8)
        initial = self.get(complete, ply=0)
        self.assertEqual(initial["fen"], chess.STARTING_FEN)
        self.assertEqual(initial["history"], [])
        self.assertEqual(initial["timeline"], complete["timeline"])
        self.assertNotEqual(historical["fen"], complete["fen"])
        self.assertEqual(historical["history"][-1]["uci"], "f8e7")

        calls = []

        async def analyse(board, roots=None, **_):
            calls.append(board.copy())
            moves = list(roots or board.legal_moves)
            return {"line": move_line(board, moves[:1]), "depth": 15,
                    "score": {"cp": 0, "winner": None, "mate": None}}

        body = {"game_id": complete["game"]["id"], "start": historical["start"], "moves": complete["game"]["moves"][:8],
                "ply": 8, "last_move": "f8e7", "white": historical["white"], "revision": 22, "historical": True,
                "mode": "direct", "provider": "local"}
        with patch.object(self.client.app.state.engine, "analyse", side_effect=analyse):
            for question, expected in [
                ("Pourquoi ce coup est-il une erreur ?", "Be7"),
                ("Quelle était la menace ?", "Ressource"),
                ("Qu’aurais-je dû jouer ?", "avant Be7"),
                ("Quel était mon meilleur plan ?", "Blancs"),
                ("Et si j’avais joué Cf5 ?", "Nf5"),
                ("Pourquoi Stockfish préfère-t-il ce coup ?", "Be7"),
            ]:
                with self.subTest(question=question):
                    answer = self.client.post("/api/coach", json={**body, "question": question})
                    self.assertEqual(answer.status_code, 200, answer.text)
                    result = answer.json()
                    self.assertIn(expected, result["text"])
                    self.assertEqual((result["fen"], result["revision"], result["ply"], result["game_id"]),
                                     (historical["fen"], 22, 8, complete["game"]["id"]))
        self.assertEqual(len(calls[0].move_stack), 7)
        self.assertEqual(calls[-3].peek().uci(), "h4f5")
        self.assertEqual(self.get(complete), complete)
        bad = self.client.post("/api/coach", json={**body, "last_move": "e2e4", "question": "Pourquoi ?"})
        self.assertEqual(bad.status_code, 409)


class OpponentTest(unittest.IsolatedAsyncioTestCase):
    async def test_skill_is_set_if_supported_at_every_level(self):
        board = chess.Board()
        for supports_skill in (True, False):
            engine = MagicMock()
            engine.options = {"Threads", "Hash", "Skill Level"} if supports_skill else {"Threads"}
            engine.play.return_value.move = chess.Move.from_uci("e2e4")
            manager = MagicMock()
            manager.__enter__.return_value = engine
            with patch("chess.engine.SimpleEngine.popen_uci", return_value=manager):
                opponent = StockfishOpponent("local-engine")
                for level in range(21):
                    self.assertEqual(await opponent.play(board, level), chess.Move.from_uci("e2e4"))
                    options = engine.configure.call_args.args[0]
                    self.assertEqual(options.get("Skill Level"), level if supports_skill else None)

    async def test_real_game_with_engine_mating_on_its_turn(self):
        path = engine_path()
        if not path:
            self.skipTest("Stockfish introuvable.")
        opponent = StockfishOpponent(path)
        for level in (0, 10, 20):
            board = chess.Board()
            self.assertIn(await opponent.play(board, level), board.legal_moves)
        board = chess.Board(MATE)
        board.push(await opponent.play(board, 20))
        self.assertTrue(board.is_checkmate())
