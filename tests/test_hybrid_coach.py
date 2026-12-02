import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import chess
from fastapi.testclient import TestClient
from backend import hybrid_coach as hybrid
from backend.conversational_coach import Conversation
from backend.main import CoachRequest, create_app
from backend.game_store import GameStore
from backend.performance import PerformanceJobs
from backend.stockfish_service import Stockfish, engine_path
from backend.coach_tools import ToolError
from test_coach_agent import mock_engine


class HybridTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.store = hybrid.StateStore(self.directory / 'hybrid.sqlite3')
        self.board = chess.Board()
        self.engine = mock_engine()
        self.data = CoachRequest(question='Comment préparer une attaque ?', provider='ollama', mode='direct',
                                 coach_mode='hybrid', conversation_id='one')
        self.baseline = AsyncMock(return_value={'text': 'Le coach classique.', 'source': 'local'})
        self.complete = self.enterContext(patch.object(hybrid.llm_service, 'complete', new_callable=AsyncMock))
        self.explain = self.enterContext(patch.object(hybrid.llm_service, 'explain', new_callable=AsyncMock,
                                                    return_value='Examinez la coordination autour de h3 et les réponses adverses.'))
        def synthesize(*args, **kwargs):
            findings = kwargs['analysis_context'].get('conclusions_utilisables', {})
            return ({'answer': self.explain.return_value, 'used_claims': list(findings)}
                    if findings else self.explain.return_value)
        self.explain.side_effect = synthesize
        self.references = self.enterContext(patch.object(hybrid, 'references', new_callable=AsyncMock, return_value=[]))
        self.complete.side_effect = lambda provider, messages, schema, **kwargs: {
            'agent': __import__('json').loads(messages[-1]['content'])['agent'],
            'claims': [{'kind': 'interpretation', 'text': 'La coordination autour de h3 mérite une vérification.', 'evidence_ids': ['e1']}],
            'uncertainty': 'Recherche limitée.', 'investigate_uci': []}

    async def ask(self, data=None):
        return await hybrid.respond(data or self.data, self.board, self.engine, baseline=self.baseline,
                                    history=[], store=self.store)

    async def test_specialists_synthesis_then_followup_reuses_everything(self):
        result = await self.ask()
        self.assertEqual(result['coaching']['agents'], ['fight', 'defense'])
        self.assertTrue(result['coaching']['state_saved'])
        self.assertEqual(self.complete.await_count, 2)
        self.assertEqual(self.engine.analyse_multi.await_count, 1)
        result = await self.ask(self.data.model_copy(update={'question': 'Plus simplement'}))
        self.assertTrue(result['coaching']['reused'])
        self.assertEqual(self.complete.await_count, 2)
        self.assertEqual(self.engine.analyse_multi.await_count, 1)
        self.assertEqual(self.explain.await_count, 2)
        self.assertTrue(self.explain.call_args.kwargs['analysis_context']['echanges_recents'])
        self.baseline.assert_not_awaited()

    async def test_switch_reuses_engine_and_disagreement_refreshes(self):
        await self.ask()
        result = await self.ask(self.data.model_copy(update={'question': 'Comment défendre mon roi ?'}))
        self.assertEqual(result['coaching']['agents'], ['defense'])
        self.assertEqual(self.engine.analyse_multi.await_count, 1)
        result = await self.ask(self.data.model_copy(update={'question': 'Je ne suis pas d’accord'}))
        self.assertEqual(result['coaching']['agents'], ['defense'])
        self.assertEqual(self.engine.analyse_multi.await_count, 2)

    async def test_identity_invalidates_revision_provider_and_player(self):
        key = hybrid.identity(self.data, self.board, None)
        for change in ({'revision': 2}, {'provider': 'openrouter'}, {'game_id': 'other'}):
            self.assertNotEqual(key, hybrid.identity(self.data.model_copy(update=change), self.board, None))
        self.assertNotEqual(key, hybrid.identity(self.data, self.board, chess.BLACK))
        await self.ask()
        result = await self.ask(self.data.model_copy(update={'question': 'Why?', 'revision': 2}))
        self.assertFalse(result['coaching']['reused'])

    async def test_theory_does_not_call_engine_or_specialists(self):
        result = await self.ask(self.data.model_copy(update={'question': 'Qu’est-ce que la prophylaxie ?'}))
        self.assertEqual(result['coaching']['intent'], 'theory')
        self.engine.analyse_multi.assert_not_awaited()
        self.complete.assert_not_awaited()

    async def test_local_and_guided_bypass_hybrid(self):
        for changes in ({'provider': 'local'}, {'mode': 'guided', 'question': 'Un indice sans solution'}):
            result = await self.ask(self.data.model_copy(update=changes))
            self.assertEqual(result['source'], 'local')
        self.complete.assert_not_awaited()
        self.engine.analyse_multi.assert_not_awaited()

    async def test_provider_forwarded(self):
        await self.ask(self.data.model_copy(update={'provider': 'openrouter'}))
        self.assertTrue(all(c.args[0] == 'openrouter' for c in self.complete.call_args_list))
        self.assertEqual(self.explain.call_args.args[0], 'openrouter')

    async def test_malformed_specialist_returns_to_baseline(self):
        self.complete.side_effect = None
        self.complete.return_value = {'agent': 'invented'}
        self.assertEqual((await self.ask())['source'], 'local')
        self.baseline.assert_awaited_once()

    async def test_invalid_final_claim_returns_to_baseline(self):
        self.explain.return_value = 'Le cavalier noir en f3 attaque votre roi.'
        self.assertEqual((await self.ask())['source'], 'local')
        self.baseline.assert_awaited_once()

    async def test_budget_and_illegal_candidate(self):
        gateway = hybrid.EvidenceGateway(self.board, self.engine)
        await gateway.initial(self.board)
        await gateway.candidate(self.board, 'e2e4')
        await gateway.candidate(self.board, 'e2e4')
        with self.assertRaises(ToolError):
            await gateway.candidate(self.board, 'd2d4')
        with self.assertRaises(ValueError):
            await gateway.candidate(self.board, 'e2e5')
        self.assertEqual(self.engine.analyse_multi.await_count, 2)
        self.assertEqual(self.board.fen(), chess.STARTING_FEN)

    async def test_unknown_reference_and_false_engine_claim_rejected(self):
        turn = Conversation(self.board, self.data.question, 'direct', [])
        request = hybrid.AgentInput(agent='fight', question='Attack?', fen=self.board.fen(), player=None,
                                    evidence={'e1': {'kind': 'observation', 'text': 'Fact.'}})
        for claim in [hybrid.Claim(kind='engine', text='Forced mate.', evidence_ids=['e1']),
                      hybrid.Claim(kind='observed', text='Fact.', evidence_ids=['missing']),
                      hybrid.Claim(kind='interpretation', text='Forced mate in three.')]:
            finding = hybrid.Finding(agent='fight', claims=[claim], uncertainty='Limited.')
            with self.assertRaises(ValueError):
                hybrid.validate_finding(finding, request, turn)

    async def test_store_survives_new_instance_and_is_position_scoped(self):
        await self.ask()
        key = hybrid.identity(self.data, self.board, None)
        restored = hybrid.StateStore(self.store.path).load('one', key)
        self.assertTrue(restored.findings)
        self.assertIsNone(self.store.load('one', 'changed'))
        self.assertIsNone(self.store.load('other', key))

    async def test_unrelated_theory_discards_previous_position_evidence(self):
        await self.ask()
        result = await self.ask(self.data.model_copy(update={'question': 'What is opposition?'}))
        self.assertEqual(result['coaching']['intent'], 'theory')
        self.assertEqual(result['coaching']['evidence_ids'], [])
        self.assertEqual(self.engine.analyse_multi.await_count, 1)

    async def test_targeted_investigations_remain_shared_and_bounded(self):
        original = self.complete.side_effect
        def investigate(*args, **kwargs):
            output = original(*args, **kwargs)
            output['investigate_uci'] = ['e2e4', 'd2d4']
            return output
        self.complete.side_effect = investigate
        result = await self.ask()
        self.assertEqual(result['coaching']['agents'], ['fight', 'defense'])
        self.assertEqual(self.engine.analyse_multi.await_count, 2)
        self.assertLessEqual(self.complete.await_count, 4)
        self.assertEqual(self.board.fen(), chess.STARTING_FEN)

    async def test_persistence_failure_keeps_validated_answer(self):
        with patch.object(self.store, 'save', side_effect=__import__('sqlite3').OperationalError('failure')):
            result = await self.ask()
        self.assertEqual(result['source'], 'ollama')
        self.assertFalse(result['coaching']['state_saved'])

    async def test_engine_failure_falls_back(self):
        from backend.stockfish_service import EngineUnavailable
        self.engine.analyse_multi.side_effect = EngineUnavailable('missing')
        self.assertEqual((await self.ask())['source'], 'local')


class HybridHttpTests(unittest.TestCase):
    def test_route_is_optional_and_guided_remains_classic(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with TestClient(create_app(Stockfish(None), agent_enabled=False,
                games=GameStore(directory / 'games.sqlite3'),
                performance=PerformanceJobs(directory / 'performance.sqlite3', None, 15))) as client:
            with patch('backend.main.hybrid_respond', new_callable=AsyncMock,
                       return_value={'source': 'ollama', 'text': 'Réponse spécialisée.'}) as run:
                base = {'question': 'Qu’est-ce que le roque ?', 'mode': 'direct', 'provider': 'local'}
                self.assertEqual(client.post('/api/coach', json=base).status_code, 200)
                run.assert_not_awaited()
                response = client.post('/api/coach', json=base | {'coach_mode': 'hybrid', 'conversation_id': 'one', 'provider': 'ollama'})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()['text'], 'Réponse spécialisée.')
                run.assert_awaited_once()
                self.assertEqual(client.post('/api/coach', json=base | {'coach_mode': 'unknown'}).status_code, 422)


class RealGatewayTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_stockfish_lines_are_legal_and_white_perspective(self):
        path = engine_path()
        if not path:
            self.skipTest('Stockfish unavailable')
        engine = Stockfish(path, depth=8, seconds=0.1)
        try:
            board = chess.Board()
            gateway = hybrid.EvidenceGateway(board, engine)
            await gateway.initial(board)
            rows = [row for row in gateway.tools.evidence.rows.values() if row['kind'] == 'engine']
            self.assertTrue(rows)
            for row in rows:
                self.assertIn('score_white', row)
                replay = chess.Board(row['fen'])
                for step in row['line']:
                    replay.push_uci(step['uci'])
        finally:
            await engine.close()
