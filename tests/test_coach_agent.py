import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

import chess
from fastapi.testclient import TestClient

from backend.chess_analysis import move_line
from backend.coach_agent import CoachAgent
from backend.coach_orchestrator import coach
from backend.llm_service import LLMUnavailable
from backend.main import active_coach, create_app
from backend.stockfish_service import Stockfish, engine_path

MOVES = "e2e4 e7e5 g1f3 b8c6 g2g3 g8f6 f3h4 f8e7".split()


def mock_engine():
    engine = Stockfish(None)

    async def analyse(board, roots=None, *, count=1):
        moves = list(roots or board.legal_moves)[:count]
        return [{"score": {"cp": 15 - 12 * i, "mate": None, "winner": None},
                 "depth": 8, "line": move_line(board, [move])}
                for i, move in enumerate(moves)]

    engine.analyse_multi = AsyncMock(side_effect=analyse)
    engine.analyse = AsyncMock()
    return engine


def tool(name, **arguments):
    return {"tool": name, "arguments": arguments}


def final(answer):
    return {"tool": "final", "answer": answer}


class AgentTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.board = chess.Board()
        for move in MOVES:
            self.board.push_uci(move)
        self.engine = mock_engine()
        self.agent = CoachAgent()
        self.agent.capabilities.native = AsyncMock(return_value=False)

    async def ask(self, question, responses, **kwargs):
        with patch("backend.coach_agent.complete", side_effect=responses) as model:
            answer = await coach(self.board, question, "auto", "ollama", self.engine, agent=self.agent, **kwargs)
        return answer, model

    async def test_compare_then_check_a_reply_without_extra_engine_searches(self):
        result, model = await self.ask("Pourquoi h3 est-il moins intéressant que Cf5 ?", [
            tool("get_position_context"),
            tool("compare_moves", moves=["h3", "Cf5"]),
            tool("compare_moves", moves=["h3", "Cf5"]),
            tool("analyze_position", after=["Cf5"]),
            final("Comparez h3 [[e5]] et Cf5 [[e6]]. Le calcul des réponses aide à départager leurs idées."),
        ])
        self.assertEqual(result["source"], "ollama", result)
        self.assertIn("Cf5", result["text"])
        self.assertNotIn("[[", result["text"])
        self.assertEqual(self.engine.analyse_multi.await_count, 2)
        calls = self.engine.analyse_multi.await_args_list
        self.assertEqual({m.uci() for m in calls[0].args[1]}, {"h2h3", "h4f5"})
        self.assertEqual(calls[0].kwargs["count"], 2)
        self.assertEqual(calls[1].args[0].peek().uci(), "h4f5")
        self.assertEqual(model.await_count, 5)

    async def test_illegal_candidate_short_circuits(self):
        result, model = await self.ask("Est-ce intéressant de jouer h5 ici ?", [])
        self.assertIn("illégal", result["text"])
        model.assert_not_awaited()
        self.engine.analyse_multi.assert_not_awaited()

    async def test_strategic_plan_and_conversational_refinement(self):
        context = [{"question": "Quel est le plan ?", "answer": "Je commencerais par améliorer les pièces.",
                    "fen": self.board.fen()}]
        result, model = await self.ask("Je ne suis pas convaincu.", [
            tool("get_position_context"), final("Cherchez une tâche pour chaque pièce avant de fixer un objectif de pion."),
        ], history=context)
        self.assertEqual(result["source"], "ollama")
        self.assertIn("Je ne suis pas convaincu", model.await_args.args[1][2]["content"])
        self.assertIn("Je commencerais", model.await_args.args[1][2]["content"])
        self.engine.analyse_multi.assert_not_awaited()

    async def test_vague_what_if_reuses_position_and_candidate(self):
        prior = [{"question": "Pourquoi Cf5 est intéressant ici ?", "answer": "C’est un candidat."}]
        result, model = await self.ask("Et si je joue ça ?", [
            tool("analyze_position", after=["Cf5"]),
            final("Examinez d’abord la réponse noire calculée [[e1]]."),
        ], history=prior)
        self.assertEqual(result["source"], "ollama", result)
        context = json.loads(model.await_args.args[1][2]["content"])
        self.assertEqual(context["intention_suggeree"], "consequence")
        self.assertEqual(context["coups_cites"], ["Nf5"])

    async def test_threat_is_not_presented_as_actual_turn(self):
        result, model = await self.ask("Quelle est la menace ?", [
            tool("detect_threats"),
            final("La réponse est concrète [[e1]]."),
            final("Si les Noirs avaient le trait, cette ressource calculée mérite attention [[e1]]."),
        ])
        self.assertEqual(result["source"], "ollama")
        self.assertIn("avaient le trait", result["text"])
        self.assertEqual(self.engine.analyse_multi.await_count, 1)
        self.assertIn("agent_hypothetical_scope", model.await_args.args[1][2]["content"])
        self.assertFalse(self.engine.analyse_multi.await_args.args[0].turn)

    async def test_unknown_tool_invalid_args_and_budget_use_deterministic_fallback(self):
        with patch.dict("os.environ", {"COACH_AGENT_TOOLS": "2"}):
            result, model = await self.ask("Quel est le plan ?", [
                tool("shell"), tool("analyze_position", count=True, reference="elsewhere"),
                tool("analyze_position"),
            ])
        self.assertEqual(result["source"], "local")
        self.assertEqual(result["agent_fallback"], "agent_tool_budget")
        messages = model.await_args.args[1]
        self.assertIn("unknown_tool", messages[2]["content"])
        self.assertIn("invalid_tool_arguments", messages[2]["content"])
        self.engine.analyse_multi.assert_not_awaited()

    async def test_unavailable_provider_reports_original_error(self):
        result, _ = await self.ask("Quel est le meilleur coup ?", [
            LLMUnavailable("service", reason="http_429"),
        ])
        self.assertEqual(result["fallback_reason"], "http_429")
        self.engine.analyse_multi.assert_not_awaited()

    async def test_general_and_guided_do_not_enter_planner(self):
        with patch("backend.coach_orchestrator.discuss", return_value={
            "kind": "general", "answer": "Un clouage limite les déplacements."
        }):
            result, model = await self.ask("Qu’est-ce qu’un clouage ?", [])
        self.assertIn("clouage", result["text"])
        model.assert_not_awaited()
        with patch("backend.coach_orchestrator.explain", return_value={
            "answer": "Quels échecs légaux laisseraient le moins de réponses ?"
        }) as author:
            result, model = await self.ask("Mat en 1 ? Ne me donne pas la solution.", [])
        self.assertEqual(result["source"], "ollama")
        self.assertNotRegex(result["text"], r"\b[a-h][1-8]\b")
        author.assert_awaited_once()
        model.assert_not_awaited()

    async def test_native_calls_have_matching_tool_result(self):
        self.agent.capabilities.native = AsyncMock(return_value=True)
        with patch("backend.coach_agent.complete", side_effect=[
            {"tool_calls": [{"id": "call_1", "type": "function", "function": {
                "name": "analyze_position", "arguments": "{}"}}]},
            {"content": '{"answer":"Voici la ressource calculée [[e1]]."}'},
        ]) as model:
            result = await coach(self.board, "Quel est le meilleur coup ?", "direct", "openrouter",
                                 self.engine, agent=self.agent)
        self.assertEqual(result["source"], "openrouter", result)
        self.assertEqual(model.await_args.args[1][-1]["tool_call_id"], "call_1")
        self.assertIn("e1", model.await_args.args[1][-1]["content"])

    async def test_native_endpoint_rejection_switches_to_json(self):
        self.agent.capabilities.native = AsyncMock(return_value=True)
        result, model = await self.ask("Quel est le meilleur coup ?", [
            LLMUnavailable("unsupported", reason="http_400"),
            tool("analyze_position"),
            final("Voici la ressource calculée [[e1]]."),
        ])
        self.assertEqual(result["source"], "ollama", result)
        self.assertIsNotNone(model.await_args_list[0].kwargs["tools"])
        self.assertIsNone(model.await_args_list[1].kwargs["tools"])

    async def test_disconnection_cancels_work(self):
        running = asyncio.Event()
        cancelled = asyncio.Event()

        async def wait():
            running.set()
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()

        async def receive():
            await running.wait()
            return {"type": "http.disconnect"}

        request = type("Request", (), {"receive": staticmethod(receive)})()
        from fastapi import HTTPException
        with self.assertRaises(HTTPException) as error:
            await active_coach(request, wait())
        self.assertEqual(error.exception.status_code, 499)
        self.assertTrue(cancelled.is_set())


class AgentHttpTest(unittest.TestCase):
    def test_route_filters_other_position_and_guided_analysis_omits_line(self):
        engine = mock_engine()
        board = chess.Board()
        engine.analyse.return_value = {"score": {"cp": 13, "mate": None, "winner": None},
                                       "line": move_line(board, [chess.Move.from_uci("e2e4")]), "depth": 9}
        with (patch("backend.coach_agent.Capabilities.native", return_value=False),
              patch("backend.coach_agent.complete", side_effect=[
                  tool("get_position_context"), final("Commencez par l’activité des pièces.")
              ]) as model, TestClient(create_app(engine)) as client):
            response = client.post("/api/coach", json={
                "question": "Quel est le plan ?", "provider": "ollama", "revision": 3,
                "history": [{"question": "Autre position", "answer": "secret-test", "fen": "elsewhere"}],
            }).json()
            hidden = client.post("/api/analysis", json={"hide_solution": True}).json()
        self.assertEqual(response["revision"], 3)
        self.assertEqual(response["provider_used"], "ollama")
        self.assertNotIn("secret-test", model.await_args.args[1][2]["content"])
        self.assertNotIn("preuves", response)
        self.assertEqual(hidden["line"], [])
        self.assertTrue(hidden["solution_hidden"])


@unittest.skipUnless(engine_path(), "Stockfish requis")
class MultiPVTest(unittest.IsolatedAsyncioTestCase):
    async def test_common_depth_legal_pvs_and_cache_isolation(self):
        engine = Stockfish(engine_path(), depth=8, seconds=0.35)
        board = chess.Board()
        roots = [chess.Move.from_uci(move) for move in ("d2d4", "e2e4")]
        try:
            with patch.object(engine, "_multi", wraps=engine._multi) as search:
                result = await engine.analyse_multi(board, roots, count=2)
                self.assertEqual(len({row["depth"] for row in result}), 1)
                self.assertEqual({row["line"][0]["uci"] for row in result}, {"d2d4", "e2e4"})
                for row in result:
                    replay = board.copy()
                    for step in row["line"]:
                        replay.push_san(step["san"])
                result[0]["line"].clear()
                result = await engine.analyse_multi(board, roots[::-1], count=2)
                self.assertTrue(result[0]["line"])
                self.assertEqual(search.call_count, 1)
                board.push_uci("g1f3")
                await engine.analyse_multi(board, count=2)
                self.assertEqual(search.call_count, 2)
        finally:
            await engine.close()

class CurrentFenToolRecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_exact_current_fen_is_not_treated_as_a_move(self):
        from backend.coach_tools import CoachTools
        board=chess.Board();board.push_san('e4');board.push_san('c6')
        engine=mock_engine()
        tools=CoachTools(board,engine,normalize=lambda value:value)
        result=await tools.call('analyze_position',{'after':[board.fen()],'count':1})
        self.assertEqual(result['fen'],board.fen())
        engine.analyse_multi.assert_awaited_once()
        again=await tools.call('analyze_position',{'after':[],'count':1})
        self.assertEqual(again,result)
        engine.analyse_multi.assert_awaited_once()

    async def test_other_fen_and_illegal_variants_are_still_rejected(self):
        from backend.coach_tools import CoachTools,ToolError
        board=chess.Board();board.push_san('e4');board.push_san('c6')
        engine=mock_engine();tools=CoachTools(board,engine,normalize=lambda value:value)
        for arguments in [{'after':[chess.STARTING_FEN]},{'after':['e2e5']},{'fen':board.fen()}]:
            with self.subTest(arguments=arguments),self.assertRaises(ToolError):
                await tools.call('analyze_position',arguments)
        engine.analyse_multi.assert_not_awaited()

    async def test_false_access_error_after_success_gets_model_authored_repair(self):
        from backend.conversational_coach import respond
        board=chess.Board();board.push_san('e4');board.push_san('c6')
        agent=CoachAgent();agent.capabilities.native=AsyncMock(return_value=False)
        responses=[tool('get_position_context'),final('Il y a un problème avec les arguments pour accéder aux informations.'),
                   final('Le pion blanc en e4 contrôle d5 et f5.')]
        with patch('backend.coach_agent.complete',side_effect=responses) as author:
            answer=await respond(agent,board,'Que penses-tu de la position actuelle ?','direct','ollama',mock_engine())
        self.assertEqual(answer['source'],'ollama')
        self.assertEqual(answer['text'],'Le pion blanc en e4 contrôle d5 et f5.')
        self.assertEqual(author.await_count,3)
        self.assertIn('agent_false_access_error',json.dumps(author.call_args.args,ensure_ascii=False))
