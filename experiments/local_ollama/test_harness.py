"""Harness tests only: these simulated calls do not validate a real provider."""
import unittest
import asyncio
from contextlib import ExitStack
from unittest.mock import AsyncMock, patch

import chess
from experiments.local_ollama import run as lab
from backend.position_evidence import PositionEvidence


class HarnessTests(unittest.IsolatedAsyncioTestCase):
    async def test_cancelled_generation_remains_inspectable(self):
        capture = lab.Capture()
        with patch.object(lab.llm_service, 'complete', new_callable=AsyncMock,
                          side_effect=asyncio.CancelledError), ExitStack() as stack:
            capture.install(stack)
            with self.assertRaises(asyncio.CancelledError):
                await lab.llm_service.complete('ollama', [], None, task='direct_candidate')
        self.assertEqual(capture.attempts[0]['status'], 'cancelled')
        self.assertEqual(capture.attempts[0]['reason'], 'deadline_or_cancellation')

    def test_cases_are_legal_and_illegal_candidates_are_explicit(self):
        data = lab.cases()
        self.assertEqual(len(data), 12)
        self.assertEqual(len({c['fen'] for c in data}), 3)
        self.assertTrue(all(chess.Board(c['fen']).is_valid() for c in data))
        self.assertFalse(lab.legality(data[3])['legal'])
        self.assertTrue(lab.legality(data[0])['legal'])

    async def test_b_does_not_substitute_dynamic_or_fake_output(self):
        case = lab.cases()[1]
        with patch.object(lab.direct_coach, 'answer', new_callable=AsyncMock) as author:
            row = await lab.run_method('B', case, 1, type('Engine', (), {'calls': []})(), None, lab.Events())
        self.assertEqual(row['status'], 'unsupported')
        self.assertIsNone(row['text'])
        self.assertIsNone(row['provider_called'])
        author.assert_not_awaited()

    async def test_a_keeps_exact_response_even_if_audit_rejects(self):
        original = 'Le cavalier en e5 attaque le roi.'
        with patch.object(lab.local_coach, 'coach', new_callable=AsyncMock,
                          return_value={'source': 'local', 'text': original}):
            row = await lab.run_method('A', lab.cases()[0], 1, type('Engine', (), {'calls': []})(), None, lab.Events())
        self.assertEqual(row['text'], original)
        self.assertEqual(row['status'], 'local_completed')
        self.assertEqual(row['local_posthoc_validation']['status'], 'rejected')

    async def test_c_preserves_question_base_and_rejected_attempt(self):
        case = lab.cases()[0]
        board = chess.Board(case['fen'])
        evidence = PositionEvidence()
        evidence.line(board, [board.parse_san('e5')], 'candidate')
        base = {'text': 'Texte local exact.', 'evidence': evidence.rows,
                'legality': lab.legality(case), 'routing_issues': [], 'duration_ms': 10, 'record_id': 'A'}
        good = 'Après e5, le pion en e5 contrôle d6 et f6.'
        calls = []

        async def complete(provider, messages, schema, **kwargs):
            calls.append(messages)
            lab.provider_called.set('ollama')
            lab.model_used.set('simulated-test-only')
            return {'answer': 'Le cavalier en e5 attaque le roi.' if len(calls) == 1 else good}

        with patch.object(lab.llm_service, 'complete', side_effect=complete):
            row = await lab.run_method('C', case, 1, type('Engine', (), {'calls': []})(), base, lab.Events())
        self.assertEqual(row['status'], 'accepted')
        self.assertEqual(row['text'], good)
        self.assertEqual(len(row['attempts']), 2)
        self.assertIn('cavalier en e5', row['attempts'][0]['text'])
        self.assertEqual(row['validation_checks'][0]['status'], 'rejected')
        self.assertIn(case['question'], calls[0][1]['content'])
        self.assertIn(base['text'], calls[0][1]['content'])
        self.assertIn('correction_factuelle', calls[1][1]['content'])

    async def test_c_double_rejection_is_retained_without_final_prose(self):
        case = lab.cases()[0]
        base = {'text': 'Base exacte', 'evidence': {}, 'legality': lab.legality(case),
                'routing_issues': [], 'duration_ms': 10, 'record_id': 'A'}
        with patch.object(lab.llm_service, 'complete', new_callable=AsyncMock,
                          return_value={'answer': 'Le cavalier en e5 attaque le roi.'}):
            row = await lab.run_method('C', case, 1, type('Engine', (), {'calls': []})(), base, lab.Events())
        self.assertEqual(row['status'], 'rejected')
        self.assertIsNone(row['text'])
        self.assertEqual(len(row['attempts']), 2)
        self.assertEqual(row['validation_checks'][-1]['status'], 'rejected')
        self.assertTrue(row['reason'])


if __name__ == '__main__':
    unittest.main()
