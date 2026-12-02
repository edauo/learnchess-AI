import unittest
from unittest.mock import AsyncMock, patch

import chess
import chess.engine
from fastapi.testclient import TestClient

from backend.chess_analysis import move_line, position
from backend.coach_orchestrator import coach
from backend.llm_service import LLMUnavailable, explain
from backend.main import create_app
from backend.response_validator import validated_line
from backend.stockfish_service import EngineUnavailable, Stockfish, engine_path, score_data

ONLY_H3 = "8/8/8/8/7p/1b6/2k4P/K7 w - - 0 1"
MATE_IN_ONE = "7k/8/5KQ1/8/8/8/8/8 w - - 0 1"


class RulesTest(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(TestClient(create_app(Stockfish(None))))

    def test_legal_move_replay_and_navigation(self):
        move = self.client.post("/api/move", json={"move": "e2e4", "revision": 8}).json()
        self.assertEqual(move["history"], [{"san": "e4", "uci": "e2e4", "number": 1, "white": True}])
        self.assertFalse(move["white"])
        self.assertEqual(move["revision"], 8)
        replay = self.client.post("/api/position", json={"start": move["start"], "moves": ["e2e4"]}).json()
        self.assertEqual(move["fen"], replay["fen"])
        self.assertEqual(move["history"], replay["history"])
        initial = self.client.post("/api/position", json={"start": move["start"]}).json()
        self.assertEqual(initial["fen"], chess.STARTING_FEN)

    def test_illegal_move_fen_and_history(self):
        for endpoint, body in [
            ("move", {"move": "e2e5"}), ("move", {"move": "0000"}),
            ("position", {"start": "8/8/8/8/8/8/8/8 w - - 0 1"}),
            ("position", {"moves": ["e2e4", "e4e5"]}),
            ("position", {"moves": ["0000"]}),
        ]:
            with self.subTest(endpoint=endpoint, body=body):
                self.assertEqual(self.client.post("/api/" + endpoint, json=body).status_code, 422)

    def test_special_moves_and_checkmate(self):
        examples = [
            ("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1g1", "O-O"),
            ("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1", "e5d6", "exd6"),
            ("7k/P7/8/8/8/8/8/7K w - - 0 1", "a7a8n", "a8=N"),
            (MATE_IN_ONE, "g6g7", "Qg7#"),
        ]
        for fen, uci, san in examples:
            result = self.client.post("/api/move", json={"start": fen, "move": uci}).json()
            self.assertEqual(result["history"][0]["san"], san)
        self.assertEqual(result["outcome"], "CHECKMATE")
        self.assertEqual(result["check"], "h8")
        self.assertEqual(result["legal"], [])
        terminal = self.client.post("/api/analysis", json={"start": MATE_IN_ONE, "moves": ["g6g7"]}).json()
        self.assertEqual(terminal["score"], {"cp": None, "mate": 0, "winner": "Blancs"})

    def test_analysis_missing_engine(self):
        response = self.client.post("/api/analysis", json={})
        self.assertEqual(response.status_code, 503)
        result = self.client.post("/api/coach", json={"question": "Pourquoi h3 ?"}).json()
        self.assertIn("h3", result["text"])
        self.assertIn("contrôle g4", result["text"])
        self.assertEqual(result["source"], "moteur indisponible")

    def test_orientation_and_mate(self):
        self.assertEqual(score_data(chess.engine.PovScore(chess.engine.Cp(52), chess.BLACK).white())["cp"], -52)
        self.assertEqual(score_data(chess.engine.Mate(-3)), {"cp": None, "mate": -3, "winner": "Noirs"})
        self.assertEqual(score_data(chess.engine.Mate(0), True)["winner"], "Blancs")


def fixture(board, uci_moves, cp):
    return {"line": move_line(board, [chess.Move.from_uci(move) for move in uci_moves]),
            "depth": 14, "score": score_data(chess.engine.Cp(cp))}


class CoachingTest(unittest.IsolatedAsyncioTestCase):
    async def test_h3_explicit_question_in_guided_mode(self):
        board = chess.Board(ONLY_H3)
        self.assertEqual(list(board.legal_moves), [chess.Move.from_uci("h2h3")])
        engine = Stockfish(None)
        engine.analyse = AsyncMock(return_value=fixture(board, ["h2h3", "c2d3"], -450))
        result = await coach(board, "Pourquoi h3 est-il le meilleur coup ?", "guided", "local", engine)
        self.assertIs(engine.analyse.call_args.args[0], board)
        self.assertIn("h3 est le premier choix", result["text"])
        self.assertIn("seul coup légal", result["text"])
        self.assertIn("contrôle g4", result["text"])
        self.assertNotIn("capture", result["text"])
        self.assertNotIn("?", result["text"])

    async def test_h3_is_not_assumed_best(self):
        board = chess.Board()
        engine = Stockfish(None)
        engine.analyse = AsyncMock(side_effect=[
            fixture(board, ["e2e4", "e7e5"], 35), fixture(board, ["h2h3", "d7d5"], -5),
        ])
        answer = await coach(board, "Pourquoi h3 est-il le meilleur coup ?", "auto", "local", engine)
        self.assertIn("place e4 en tête", answer["text"])
        self.assertIn("En imposant h3", answer["text"])
        self.assertIn("contrôle g4", answer["text"])
        self.assertEqual(engine.analyse.call_args.args[1], [chess.Move.from_uci("h2h3")])

    async def test_guided_and_followup(self):
        board = chess.Board()
        engine = Stockfish(None)
        engine.analyse = AsyncMock(return_value=fixture(board, ["e2e4", "e7e5"], 35))
        answer = await coach(board, "Donne-moi un indice", "auto", "local", engine, hint=2)
        self.assertIn("Comparez deux coups candidats", answer["text"])
        self.assertNotIn("e2", answer["text"])
        self.assertNotIn("e4", answer["text"])
        self.assertNotIn("e5", answer["text"])
        answer = await coach(board, "Donne-moi la réponse", "guided", "local", engine)
        self.assertIn("1. e4 1… e5", answer["text"])

    async def test_variant_and_last_move_use_correct_positions(self):
        board = chess.Board()
        engine = Stockfish(None)
        after = position(chess.STARTING_FEN, ["f2f3", "e7e5", "g2g4"])
        engine.analyse = AsyncMock(side_effect=[
            {"line": move_line(after, [chess.Move.from_uci("d8h4")]), "depth": 12,
             "score": score_data(chess.engine.Mate(-1))},
        ])
        answer = await coach(board, "Pourquoi cette variante échoue : f3 e5 g4 ?", "direct", "local", engine)
        self.assertIn("Qh4#", answer["text"])
        self.assertIn("échec et mat", answer["text"])
        self.assertEqual(engine.analyse.call_args.args[0].fen(), after.fen())
        answer = await coach(board, "Pourquoi cette variante échoue : e4 e5 e4 ?", "direct", "local", engine)
        self.assertIn("illégal", answer["text"])
        before = after.copy()
        before.pop()
        engine.analyse = AsyncMock(side_effect=[
            fixture(before, ["g1h3"], -45),
            {"line": move_line(before, [chess.Move.from_uci("g2g4"), chess.Move.from_uci("d8h4")]),
             "depth": 14, "score": score_data(chess.engine.Mate(-1))},
        ])
        answer = await coach(after, "Pourquoi mon dernier coup est mauvais ?", "direct", "local", engine)
        self.assertIn("Coup joué · 2. g4", answer["text"])
        self.assertIn("Qh4#", answer["text"])
        self.assertEqual(engine.analyse.call_args_list[0].args[0].fen(), before.fen())

    async def test_threat_is_explicitly_hypothetical(self):
        board = chess.Board("rnb1kbnr/pppp1ppp/8/4p3/4P2q/5N2/PPPP1PPP/RNBQKB1R w KQkq - 0 3")
        engine = Stockfish(None)
        hypothetical = board.copy()
        hypothetical.push(chess.Move.null())
        engine.analyse = AsyncMock(return_value=fixture(hypothetical, ["h4e4"], -100))
        result = await coach(board, "Que menace mon adversaire ?", "direct", "local", engine)
        self.assertIn("fictivement", result["text"])
        self.assertIn("Qxe4+", result["text"])
        self.assertFalse(engine.analyse.call_args.args[0].turn)

    async def test_llm_fallback_and_validation(self):
        board = chess.Board()
        engine = Stockfish(None)
        engine.analyse = AsyncMock(return_value=fixture(board, ["e2e4", "e7e5"], 35))
        for outcome in [LLMUnavailable("timeout"), {"answer": "Qh7# [[e1]]"}]:
            with patch("backend.coach_orchestrator.explain", new_callable=AsyncMock) as provider:
                if isinstance(outcome, Exception):
                    provider.side_effect = outcome
                else:
                    provider.return_value = outcome
                result = await coach(board, "Quelle est la meilleure séquence ?", "direct", "ollama", engine)
            self.assertEqual(result["source"], "repli local")
            self.assertIn("1. e4 1… e5", result["text"])
            self.assertNotIn("Qh7", result["text"])
        with patch("backend.coach_orchestrator.explain", new_callable=AsyncMock, return_value={"answer": "Une ligne possible est 1. e4 e5 [[e1]]."}):
            result = await coach(board, "Quelle est la meilleure séquence ?", "direct", "ollama", engine)
        self.assertEqual(result["source"], "ollama")
        invalid = fixture(board, ["e2e4"], 35)
        invalid["line"][0]["san"] = "Qh7#"
        with self.assertRaises(ValueError):
            validated_line(board, invalid)

    async def test_missing_openrouter_key(self):
        with patch.dict("os.environ", {"OPENROUTER_API_KEY": ""}):
            with self.assertRaises(LLMUnavailable):
                await explain("openrouter", "Pourquoi h3 ?", analysis_context={"mode": "direct"})


@unittest.skipUnless(engine_path(), "Stockfish requis pour les tests d’intégration")
class RealStockfishTest(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(TestClient(create_app(Stockfish(engine_path(), seconds=0.25))))

    def test_initial_and_changed_position(self):
        for revision, moves in [(1, []), (2, ["e2e4"]), (3, [])]:
            response = self.client.post("/api/analysis", json={"moves": moves, "revision": revision})
            self.assertEqual(response.status_code, 200, response.text)
            data = response.json()
            board = position(chess.STARTING_FEN, moves)
            self.assertEqual(data["revision"], revision)
            self.assertEqual(data["fen"], board.fen())
            self.assertTrue(validated_line(board, data))
            self.assertGreater(data["depth"], 0)

    def test_mate_and_h3(self):
        response = self.client.post("/api/analysis", json={"start": MATE_IN_ONE})
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual(data["line"][0]["san"], "Qg7#")
        self.assertEqual(data["score"]["mate"], 1)
        answer = self.client.post("/api/coach", json={
            "start": ONLY_H3, "question": "Pourquoi h3 est-il le meilleur coup ?", "mode": "guided",
        }).json()
        self.assertIn("h3 est le premier choix", answer["text"])
        self.assertIn("contrôle g4", answer["text"])
