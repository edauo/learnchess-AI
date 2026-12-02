import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
import chess
from backend.fact_guard import validate_facts
from backend.factual_validation import validate_conversation
from backend.response_validator import SelectionRejected
from backend.conversational_coach import Conversation
from backend import hybrid_coach as hybrid
from backend.main import CoachRequest, create_app, load_config
from backend.game_store import GameStore
from backend.performance import PerformanceJobs
from backend.stockfish_service import Stockfish, engine_path
from fastapi.testclient import TestClient


def audit_board():
    board = chess.Board()
    for uci in 'e2e4 e7e5 g1f3 b8c6 g2g3 g8f6 f3h4 f8e7'.split():
        board.push_uci(uci)
    return board


class FactualMilestoneTests(unittest.TestCase):
    def setUp(self):
        self.board = audit_board()
        self.row = {'kind': 'engine', 'fen': self.board.fen(), 'depth': 10,
                    'score_white': {'cp': -92, 'mate': None, 'winner': None},
                    'line': [], 'scope': 'all_legal_moves'}

    def test_t05_negative_white_score_does_not_mean_white_advantage(self):
        for text in ['Évaluation : -0,92 (point de vue des Blancs). Cela signifie que les Blancs ont un avantage non négligeable.',
                     'Score **−0.92** côté Blancs : avantage aux Blancs.',
                     'Les Blancs ont un avantage : le score est -0,92 côté Blancs.',
                     'Évaluation : 0,92 côté Blancs. Avantage aux Noirs.']:
            with self.subTest(text=text), self.assertRaisesRegex(SelectionRejected, 'fact_score_perspective'):
                validate_facts(text, self.board, {'e1': self.row})
        validate_facts('Évaluation : -0,92 (point de vue des Blancs). Les Noirs ont l’avantage.', self.board, {'e1': self.row})
        validate_facts('Le score passe de -1,14 à -0,92 : c’est moins mauvais pour les Blancs.', self.board)

    def test_t06_material_is_one_not_three(self):
        prefix = 'Après 5. Nf5 d5 6. Nxg7+ Kf8 7. Nf5, le bilan matériel évolue de '
        with self.assertRaisesRegex(SelectionRejected, 'fact_material_change'):
            validate_facts(prefix+'3 points en faveur des Blancs.', self.board)
        validate_facts(prefix+'1 point en faveur des Blancs.', self.board)
        with self.assertRaisesRegex(SelectionRejected, 'fact_material_change'):
            validate_facts(prefix+'trois points en faveur des Blancs.', self.board)

    def test_t06_kf8_is_not_the_only_reply(self):
        line = self.board.copy()
        steps = []
        for uci in 'h4f5 d7d5 f5g7 e8f8 g7f5'.split():
            steps.append({'uci': uci, 'san': line.san(chess.Move.from_uci(uci))})
            line.push_uci(uci)
        evidence = {'e1': self.row | {'line': steps}}
        with self.assertRaisesRegex(SelectionRejected, 'fact_unproven_forced_line'):
            validate_facts('Après Nxg7+, le roi noir doit se déplacer sur f8.', self.board, evidence)
        validate_facts('La variante Nxg7+ Kf8 ne prouve pas que Kf8 soit obligatoire.', self.board, evidence)

    def test_t10_markdown_does_not_hide_absent_knight(self):
        for text in ['Le Cavalier sur `g1` est bloqué par ses propres pions.',
                     'Le **cavalier blanc en g1** menace une invasion.']:
            with self.subTest(text=text), self.assertRaisesRegex(SelectionRejected, 'conversation_piece_position_contradicted'):
                validate_conversation(text, {}, self.board, guided=False, general=False)
        validate_conversation('Le cavalier blanc en h4 mérite une attention particulière.', {}, self.board, guided=False, general=False)

    def test_t12_old_fen_and_fabricated_history_rejected(self):
        old = self.board.fen(); self.board.push_uci('h4f5')
        with self.assertRaisesRegex(SelectionRejected, 'fact_stale_fen'):
            validate_facts('Position actuelle : `'+old+'`.', self.board)
        validate_facts('Ancien FEN : `'+old+'`.', self.board)
        with self.assertRaisesRegex(SelectionRejected, 'fact_played_history'):
            validate_facts('Les Blancs ont joué 1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6.', self.board)
        validate_facts('Les coups joués : 1. e4 e5 2. Nf3 Nc6 3. g3 Nf6 4. Nh4 Be7.', self.board)

    def test_free_paragraphs_and_theory_remain_possible(self):
        text = 'Imagine une équipe qui doit se coordonner.\n\nLa prudence peut préparer l’attaque : compare tes options avant de décider.'
        self.assertEqual(validate_conversation(text, {}, self.board, guided=False, general=False), text)
        validate_facts('Exemple théorique : 1. e4 c5 2. Nf3 d6.', self.board, general=True)

    def test_usage_cannot_be_declared_without_explaining_the_finding(self):
        finding = hybrid.Finding(agent='fight', claims=[hybrid.Claim(kind='interpretation', text='La pression sur g7 peut orienter la préparation de l’attaque.', evidence_ids=['e1'])], uncertainty='Recherche limitée.')
        with self.assertRaisesRegex(SelectionRejected, 'synthesis_unused_finding'):
            hybrid.validate_usage({'answer': 'Bonjour, comment allez-vous ?', 'used_claims': ['fight:0']}, [finding])
        hybrid.validate_usage({'answer': 'La pression sur g7 suggère une préparation prudente.', 'used_claims': ['fight:0']}, [finding])

    def test_final_boundary_also_checks_classic_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with TestClient(create_app(Stockfish(None), games=GameStore(root/'g.db'), performance=PerformanceJobs(root/'p.db',None,8))) as client:
                moved = self.board.copy(); moved.push_uci('h4f5')
                for text, board in [
                    ('Évaluation : -0,92 (point de vue des Blancs). Cela signifie que les Blancs ont un avantage.', self.board),
                    ('Le Cavalier sur `g1` est bloqué.', self.board),
                    ('Après 5. Nf5 d5 6. Nxg7+ Kf8 7. Nf5, le bilan matériel évolue de 3 points en faveur des Blancs.', self.board),
                    ('Position actuelle : `'+self.board.fen()+'`.', moved),
                ]:
                    with patch('backend.main.coach', new_callable=AsyncMock, return_value={'text':text,'source':'openrouter'}):
                        response = client.post('/api/coach', json={'question':'Quel est mon plan ?', 'provider':'openrouter', 'mode':'direct', 'moves':[m.uci() for m in board.move_stack]})
                    self.assertEqual(response.status_code,200)
                    self.assertNotEqual(response.json()['text'],text)
                    self.assertEqual(response.json()['validation']['status'],'rejected')


class ProviderContractTests(unittest.IsolatedAsyncioTestCase):
    async def test_both_adapters_receive_the_explicit_agent_schema(self):
        import httpx
        from backend import llm_service
        schema = hybrid.Finding.model_json_schema()
        for provider in ('ollama', 'openrouter'):
            with self.subTest(provider=provider):
                url = 'http://127.0.0.1/api/chat' if provider == 'ollama' else 'https://openrouter.ai/api/v1/chat/completions'
                content = json.dumps({'agent':'fight','claims':[],'uncertainty':'Limited.','investigate_uci':[]})
                envelope = ({'message':{'content':content},'done_reason':'stop','model':'test'} if provider == 'ollama'
                            else {'choices':[{'message':{'content':content},'finish_reason':'stop'}],'model':'test'})
                response = httpx.Response(200,json=envelope,request=httpx.Request('POST',url))
                client = AsyncMock()
                client.post.return_value = response
                manager = AsyncMock()
                manager.__aenter__.return_value = client
                with patch.dict(os.environ,{'OPENROUTER_API_KEY':'test-only','OLLAMA_URL':'http://127.0.0.1'}), patch.object(llm_service.httpx,'AsyncClient',return_value=manager):
                    await llm_service.complete(provider,[{'role':'system','content':'Role'},{'role':'user','content':'Input'}],schema,task='hybrid_specialist')
                sent = client.post.call_args.kwargs['json']
                self.assertIn('claims',sent['messages'][1]['content'])
                self.assertIn('investigate_uci',sent['messages'][1]['content'])
                if provider == 'ollama':
                    self.assertEqual(sent['format'],schema)
                else:
                    self.assertEqual(sent['response_format']['type'],'json_object')

    async def test_specialist_rejection_reason_survives_public_fallback(self):
        from backend.provider_status import public_answer
        board=audit_board()
        with tempfile.TemporaryDirectory() as d, patch.object(hybrid.llm_service,'complete',new_callable=AsyncMock,return_value={'agent':'invented'}):
            from test_coach_agent import mock_engine
            result=await hybrid.respond(CoachRequest(question='Comment attaquer ?',provider='ollama',mode='direct',conversation_id='failure'),
                board,mock_engine(),baseline=AsyncMock(return_value={'source':'repli local','fallback_reason':'service_unavailable','text':'Indisponible'}),
                history=[],store=hybrid.StateStore(Path(d)/'h.db'))
        public=public_answer(result,'ollama')
        self.assertEqual(public['coaching']['status'],'fallback')
        self.assertEqual(public['coaching']['stage'],'specialist_fight')
        self.assertIn('specialist_schema',public['coaching']['fallback_reason'])


@unittest.skipUnless(os.getenv('LEARNCHESS_LIVE_AGENTS')=='1', 'Explicit opt-in for real providers')
class LiveAgentMilestoneTests(unittest.IsolatedAsyncioTestCase):
    async def check_provider(self, provider):
        load_config()
        board = audit_board()
        engine = Stockfish(engine_path(), depth=10, seconds=.15)
        data = CoachRequest(question='Comment attaquer son roi et défendre le mien ?', provider=provider,
                            mode='direct', coach_mode='hybrid', conversation_id='milestone-live',
                            start=board.root().fen(), moves=[m.uci() for m in board.move_stack])
        fallback = AsyncMock(return_value={'source':'local', 'text':'Repli de sécurité.'})
        try:
            with tempfile.TemporaryDirectory() as directory:
                result = await hybrid.respond(data,board,engine,baseline=fallback,history=[],player=True,
                                              store=hybrid.StateStore(Path(directory)/'h.db'))
            print('LIVE_MILESTONE '+json.dumps({'provider':provider,'result':result},ensure_ascii=True),flush=True)
            self.assertEqual(result['source'],provider,result.get('coaching'))
            self.assertEqual(set(result['coaching']['agents']),{'fight','defense'})
            self.assertEqual({x.split(':')[0] for x in result['coaching']['used_claims']},{'fight','defense'})
            self.assertTrue(all(f['claims'] for f in result['coaching']['findings']))
            fallback.assert_not_awaited()
        finally:
            await engine.close()

    async def test_ollama_fight_and_defense_real(self):
        await self.check_provider('ollama')

    async def test_nvidia_fight_and_defense_real(self):
        await self.check_provider('openrouter')
