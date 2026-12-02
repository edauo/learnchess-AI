"""Pipeline contracts with simulated authors; not a claim of human pedagogical quality."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import chess
import httpx
from fastapi.testclient import TestClient

from backend.coach_agent import CoachAgent, decode
from backend.conversational_coach import Conversation, respond, scoped_history
from backend.factual_validation import validate_conversation
from backend.game_store import GameStore
from backend.llm_service import conversation_context
from backend.main import DialogueTurn, create_app
from backend.performance import PerformanceJobs
from backend.response_validator import SelectionRejected
from backend.stockfish_service import Stockfish
from test_coach_agent import MOVES, mock_engine, tool


class ConversationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.board = chess.Board()
        for uci in MOVES:
            self.board.push_uci(uci)
        self.engine = mock_engine()
        self.agent = CoachAgent()
        self.agent.capabilities.native = AsyncMock(return_value=False)

    async def ask(self, question, outputs, **context):
        with patch("backend.coach_agent.complete", side_effect=outputs) as model:
            result = await respond(self.agent, self.board, question, context.pop("mode", "auto"),
                                   context.pop("provider", "ollama"), self.engine, **context)
        return result, model

    async def test_a_b_d_h_same_author_and_history_for_explanation_objection_reformulation(self):
        history = []
        rows = [
            ("Pourquoi h3 est-il intéressant dans cette position ?",
             "Je commencerais par examiner votre intention : voulez-vous prévenir un accès au roi ou préparer un plan ?"),
            ("Je ne suis pas convaincu.",
             "Votre objection est raisonnable : mon explication précédente ne départageait pas les plans. Comparons leurs conséquences."),
            ("Explique comme si j’étais débutant.",
             "Imaginez qu’une décision de pion engage votre maison : demandons d’abord quelle porte elle protège, avant de la déplacer."),
            ("Je voulais ouvrir la colonne avec ma tour.",
             "Ouvrir une colonne est un objectif cohérent. Reste à comparer l’activité obtenue avec les concessions autour du roi."),
        ]
        for question, authored in rows:
            result, model = await self.ask(question, [authored], history=history)
            self.assertEqual(result["text"], authored)
            self.assertEqual(result["source"], "ollama")
            self.assertFalse(result["validation"]["complete"])
            context = json.loads(model.await_args.args[1][2]["content"])
            self.assertEqual(context["position_verifiee"]["fen"], self.board.fen())
            self.assertEqual(context["propos_joueur"]["question"], question)
            self.assertEqual(context["propos_joueur"]["echanges"], history)
            self.assertIsNone(model.await_args.args[2])
            history = [*history, {"question": question, "answer": authored}]
        self.engine.analyse_multi.assert_not_awaited()

    async def test_c_french_candidate_and_real_position_reach_existing_tools(self):
        result, model = await self.ask("Et si je joue Cf5 ?", [
            tool("analyze_candidate_move", move="Cf5"),
            "Jouer Cf5 est légal. Le choix de la réponse adverse mérite un examen avant de conclure.",
        ])
        self.assertEqual(result["source"], "ollama", result)
        roots = self.engine.analyse_multi.await_args.args[1]
        self.assertEqual([move.uci() for move in roots], ["h4f5"])
        self.assertEqual(self.engine.analyse_multi.await_args.args[0].fen(), self.board.fen())

    async def test_illegal_candidate_is_reported_to_author_without_engine(self):
        result, model = await self.ask("Et si je joue h5 ?", [
            tool("analyze_candidate_move", move="h5"),
            "Le coup demandé n’est pas légal dans la position affichée. Précisez votre intention et nous chercherons une possibilité légale.",
        ])
        self.assertEqual(result["source"], "ollama", result)
        self.assertIn('"legal":false', model.await_args.args[1][2]["content"])
        self.engine.analyse_multi.assert_not_awaited()

    async def test_e_theory_shares_context_but_does_not_require_engine_or_rag(self):
        text = "La Sicilienne commence par 1. e4 c5. Les Noirs contestent le centre de façon asymétrique et cherchent du contre-jeu."
        for provider in ("ollama", "openrouter"):
            result, model = await self.ask("Comment fonctionne la défense sicilienne ?", [text], provider=provider)
            self.assertEqual(result["source"], provider, result)
            self.assertEqual(result["text"], text)
            context = json.loads(model.await_args.args[1][2]["content"])
            self.assertIn("position_verifiee", context)
            self.assertIn("analyze_position", context["outils"])
        self.engine.analyse_multi.assert_not_awaited()

    async def test_f_guided_mode_repair_does_not_disclose_line(self):
        result, model = await self.ask("Ne me donne pas la solution. Aide-moi à trouver le meilleur coup.", [
            "Joue h3.", "Quelles réponses adverses obligent à reconsidérer votre idée ?",
        ])
        self.assertEqual(result["source"], "ollama", result)
        self.assertNotRegex(result["text"], r"\b[a-h][1-8]\b")
        self.assertEqual(model.await_count, 2)
        context = json.loads(model.await_args.args[1][2]["content"])
        self.assertEqual(context["correction"]["regle"], "guided_disclosure")
        self.assertNotIn("analyze_position", context["outils"])

    async def test_g_incorrect_geometry_is_repaired_once_without_replacing_prose(self):
        result, model = await self.ask("Que fait mon cavalier ?", [
            "Le cavalier h4 surveille e4.", "Le cavalier h4 surveille f5, ce qui peut aider à contester une case utile.",
        ])
        self.assertEqual(result["source"], "ollama", result)
        self.assertIn("surveille f5", result["text"])
        self.assertEqual(model.await_count, 2)
        context = json.loads(model.await_args.args[1][2]["content"])
        self.assertEqual(context["correction"]["regle"], "conversation_geometry_contradicted")
        self.assertNotIn("Continuation", result["text"])

    async def test_two_bad_drafts_remain_explicit_failure(self):
        result, model = await self.ask("Que fait mon cavalier ?", ["Le cavalier h4 surveille e4."] * 2)
        self.assertEqual(result["source"], "repli local")
        self.assertEqual(result["fallback_reason"], "conversation_geometry_contradicted")
        self.assertNotIn("text", result)
        self.assertEqual(model.await_count, 2)

    async def test_played_history_is_legal_evidence_without_engine_forecast(self):
        text = "Après Nh4, les Noirs ont joué Be7. Votre intention mérite d’être discutée."
        result, model = await self.ask("Pourquoi h3 ?", [text])
        self.assertEqual(result["source"], "ollama", result)
        self.assertEqual(result["text"], text)
        context = json.loads(model.await_args.args[1][2]["content"])
        self.assertTrue(any(row["kind"] == "played_history" for row in context["faits_python"].values()))
        self.engine.analyse_multi.assert_not_awaited()

    async def test_rag_is_an_optional_tool_and_not_position_evidence(self):
        from rag.retriever import retrieve
        result, model = await self.ask("Comment fonctionne la défense sicilienne ?", [
            tool("retrieve_chess_knowledge", query="défense sicilienne"),
            "La Sicilienne crée une structure asymétrique. Les plans dépendent ensuite de la variante.",
        ])
        self.assertEqual(result["source"], "ollama", result)
        self.assertTrue(result["references"])
        self.assertTrue(retrieve("défense sicilienne"))
        context = json.loads(model.await_args.args[1][2]["content"])
        self.assertTrue(context["documents_rag"])
        self.assertFalse(context["analyses_stockfish"])


class ContextTests(unittest.TestCase):
    def test_history_keeps_old_position_only_for_identified_same_game(self):
        board = chess.Board()
        earlier = board.fen()
        board.push_san("e4")
        turns = [DialogueTurn(question="Pourquoi h3 ?", answer="Idée à comparer.", fen=earlier, game_id="a"),
                 DialogueTurn(question="Autre partie", answer="Ne doit pas passer", fen=board.fen(), game_id="b"),
                 DialogueTurn(question="Sans identité", answer="Ancienne position", fen=earlier)]
        selected = scoped_history(turns, board, "a")
        self.assertEqual(len(selected), 1)
        self.assertTrue(selected[0]["position_historique"])
        self.assertEqual(selected[0]["question"], "Pourquoi h3 ?")
        self.assertEqual(scoped_history(turns, board, None), [])

    def test_oversized_turn_does_not_erase_earlier_usable_context(self):
        short = {"question": "Pourquoi h3 ?", "answer": "Comparer les plans."}
        long = {"question": "Pourquoi ?", "answer": "x" * 20000}
        self.assertEqual(conversation_context([short, long]), [short])

    def test_answer_envelope_and_theoretical_geometry(self):
        self.assertEqual(decode("ollama", {"answer": "Une explication libre."}, False)[0]["answer"], "Une explication libre.")
        good = "Le cavalier f3 surveille d4 et e5."
        self.assertEqual(validate_conversation(good, {}, chess.Board(), guided=False, general=True), good)
        with self.assertRaises(SelectionRejected):
            validate_conversation("Le cavalier f3 surveille e4.", {}, chess.Board(), guided=False, general=True)

    def test_illegality_is_checked_without_blocking_a_correct_explanation(self):
        text = "h5 est illégal dans cette position. Il faut revoir votre intention."
        self.assertEqual(validate_conversation(text, {}, chess.Board(), guided=False, general=False), text)
        with self.assertRaisesRegex(SelectionRejected, "conversation_false_illegality"):
            validate_conversation("h3 est illégal.", {}, chess.Board(), guided=False, general=False)
        with self.assertRaisesRegex(SelectionRejected, "guided_disclosure"):
            validate_conversation(text, {}, chess.Board(), guided=True, general=False)

    def test_theoretical_line_is_not_passed_off_as_the_played_game(self):
        board = chess.Board()
        board.push_san("e4")
        board.push_san("e5")
        with self.assertRaisesRegex(SelectionRejected, "conversation_played_history_mismatch"):
            validate_conversation("Après les coups que tu montres (1. e4 c5 2. Nf3 d6), on examine le centre.",
                                  {}, board, guided=False, general=True)
        example = "Un exemple théorique est 1. e4 c5 2. Nf3 d6."
        self.assertEqual(validate_conversation(example, {}, board, guided=False, general=True), example)

    def test_geometric_target_is_not_a_square_in_a_later_interpretation(self):
        board = chess.Board()
        board.push_san("Nf3")
        text = "Le cavalier f3 surveille e5, ce qui peut aider à contester e4 ensuite."
        self.assertEqual(validate_conversation(text, {}, board, guided=False, general=False), text)

    def test_wrong_piece_color_or_square_is_not_a_strategic_interpretation(self):
        board = chess.Board()
        board.push_san("Nf3")
        with self.assertRaisesRegex(SelectionRejected, "conversation_piece_position_contradicted"):
            validate_conversation("Le cavalier noir en f3 menace une invasion.", {}, board, guided=False, general=False)


class ConversationHttpTests(unittest.TestCase):
    def client(self, engine=None, enabled=True, flag="1"):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with patch.dict("os.environ", {"COACH_CONVERSATIONAL": flag}):
            return self.enterContext(TestClient(create_app(
                engine or Stockfish(None), conversational_enabled=enabled,
                games=GameStore(directory / "games.sqlite3"),
                performance=PerformanceJobs(directory / "performance.sqlite3", None, 15),
            )))

    def test_unified_route_uses_both_real_adapters_with_simulated_http(self):
        client = self.client()
        original = httpx.AsyncClient
        calls = []
        text = "La défense sicilienne crée du contre-jeu et une structure asymétrique."

        def transport(**options):
            def reply(request):
                calls.append(json.loads(request.content))
                if request.url.path.endswith("/api/chat"):
                    return httpx.Response(200, json={"model": "local-test", "message": {"content": text}, "done_reason": "stop"})
                return httpx.Response(200, json={"model": "nvidia/test", "choices": [{"message": {"content": text}, "finish_reason": "stop"}]})
            return original(transport=httpx.MockTransport(reply), **options)

        with (patch("backend.coach_agent.Capabilities.native", return_value=False),
              patch("backend.llm_service.httpx.AsyncClient", side_effect=transport),
              patch.dict("os.environ", {"OPENROUTER_API_KEY": "mock-private-value"})):
            for provider in ("ollama", "openrouter"):
                result = client.post("/api/coach", json={"provider": provider,
                    "question": "Comment fonctionne la défense sicilienne ?"}).json()
                self.assertEqual(result["provider_used"], provider, result)
                self.assertEqual(result["provider_called"], provider)
                self.assertEqual(result["text"], text)
                self.assertNotIn("mock-private-value", json.dumps(result))
        self.assertEqual(calls[0]["messages"], calls[1]["messages"])
        self.assertNotIn("format", calls[0])
        self.assertNotIn("response_format", calls[1])

    def test_provider_failure_never_changes_provider_or_silently_authors_local_lesson(self):
        client = self.client()
        with (patch("backend.coach_agent.Capabilities.native", return_value=False),
              patch.dict("os.environ", {"OPENROUTER_API_KEY": ""})):
            result = client.post("/api/coach", json={"provider": "openrouter", "question": "Pourquoi h3 ?"}).json()
        self.assertEqual(result["error_code"], "openrouter_key_missing")
        self.assertEqual(result["status"], "provider_error")
        self.assertIsNone(result["provider_used"])
        self.assertNotIn("validation", result)

    def test_same_game_history_survives_move_but_other_game_does_not(self):
        client = self.client()
        first = client.post("/api/games", json={"mode": "local"}).json()
        key = first["game"]["id"]
        moved = client.post(f"/api/games/{key}/moves", json={"revision": first["game"]["revision"], "move": "e2e4"}).json()
        with (patch("backend.coach_agent.Capabilities.native", return_value=False),
              patch("backend.coach_agent.complete", return_value="Je reprends votre idée en tenant compte du dernier coup.") as model):
            answer = client.post("/api/coach", json={"start": moved["start"], "moves": ["e2e4"],
                "game_id": key, "ply": 1, "white": False, "last_move": "e2e4", "provider": "ollama",
                "question": "Je ne suis pas convaincu.", "history": [
                    {"question": "Pourquoi h3 ?", "answer": "Votre intention", "fen": first["fen"], "game_id": key},
                    {"question": "Autre partie", "answer": "secret-autre-partie", "game_id": "other"}]}).json()
        self.assertEqual(answer["source"], "ollama", answer)
        context = model.await_args.args[1][2]["content"]
        self.assertIn("Votre intention", context)
        self.assertNotIn("secret-autre-partie", context)
        self.assertIn(moved["fen"], context)

    def test_rollback_and_local_choice_use_existing_coach(self):
        client = self.client(enabled=True)
        with (patch.dict("os.environ", {"COACH_CONVERSATIONAL": "0"}),
              patch("backend.main.converse") as author):
            # Activation is a startup choice; the explicit local mode always remains local.
            result = client.post("/api/coach", json={"provider": "local", "question": "Qui a le trait ?"}).json()
        self.assertEqual(result["provider_used"], "local")
        author.assert_not_called()
        rollback = self.client(flag="0")
        self.assertFalse(rollback.app.state.conversational)
