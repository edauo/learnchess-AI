import unittest
from unittest.mock import AsyncMock,patch
import chess
from backend.direct_coach import explicit_move
from backend.coach_orchestrator import coach
from backend.coach_agent import CoachAgent
from backend.factual_validation import validate_conversation
from backend.response_validator import SelectionRejected
from test_coach_agent import mock_engine

QUESTION="Pourquoi e5 est le meilleur coup d'après Stockfish ?"
def board():
 b=chess.Board()
 for m in ['e2e4','c7c6','d2d4','d7d5']:b.push_uci(m)
 return b
class DirectTests(unittest.IsolatedAsyncioTestCase):
 async def test_planner_deadline_does_not_author_python_lesson(self):
  agent=CoachAgent();agent.capabilities.native=AsyncMock(side_effect=TimeoutError)
  fallback=AsyncMock(return_value={'text':'Une leçon Python'})
  b=board()
  result=await agent.run(board=b,source=b,question='Analyse cette position',provider='ollama',
                         engine=mock_engine(),kind='position',candidates=[],normalize=lambda x:x,
                         history=[],followup=None,side='Blancs',fallback=fallback)
  self.assertEqual(result['fallback_reason'],'agent_deadline')
  self.assertNotIn('text',result);fallback.assert_not_awaited()

 def test_implicit_king_control_is_not_pawn_control(self):
  for text in ['e5 permet au roi blanc de contrôler les cases d6 et f6.',
               'Le roi blanc peut maintenant contrôler les cases d6 et f6.']:
   with self.assertRaises(SelectionRejected):
    validate_conversation(text,{},board(),guided=False,general=False)

 def test_selection_stays_narrow(self):
  self.assertEqual(explicit_move(board(),QUESTION,'direct').uci(),'e4e5')
  for q in ['Compare e5 et exd5','Et si je joue e5 ?','Pourquoi h5 est le meilleur coup ?', 'Quel est mon plan ?', 'Qu’est-ce que la prophylaxie ?']:
   self.assertIsNone(explicit_move(board(),q,'direct'))
  self.assertIsNone(explicit_move(board(),'Un indice sans solution pour e5','guided'))
 async def test_explicit_candidate_does_not_use_planner_and_stays_llm_authored(self):
  engine=mock_engine();agent=CoachAgent();agent.run=AsyncMock(side_effect=AssertionError('No planner'))
  text='Après e5, le pion en e5 contrôle d6 et f6.'
  with patch('backend.direct_coach.llm_service.explain',new_callable=AsyncMock,return_value=text),patch('rag.retriever.references',new_callable=AsyncMock,return_value=[]):
   result=await coach(board(),QUESTION,'direct','ollama',engine,agent=agent)
  self.assertEqual(result['source'],'ollama');self.assertEqual(result['text'],text)
  self.assertIn('direct_analysis',result);agent.run.assert_not_awaited()
 async def test_bad_generation_is_repaired_not_replaced_by_python(self):
  good='Après e5, le pion en e5 contrôle d6 et f6.'
  with patch('backend.direct_coach.llm_service.explain',new_callable=AsyncMock,side_effect=['Le cavalier en e5 attaque le roi.',good]) as author,patch('rag.retriever.references',new_callable=AsyncMock,return_value=[]):
   result=await coach(board(),QUESTION,'direct','ollama',mock_engine(),agent=CoachAgent())
  self.assertEqual(result['text'],good);self.assertEqual(author.await_count,2)
  self.assertIn('repair',author.call_args.kwargs)
 async def test_double_rejection_has_no_python_chess_answer(self):
  with patch('backend.direct_coach.llm_service.explain',new_callable=AsyncMock,return_value='Le cavalier en e5 attaque le roi.'),patch('rag.retriever.references',new_callable=AsyncMock,return_value=[]):
   result=await coach(board(),QUESTION,'direct','ollama',mock_engine(),agent=CoachAgent())
  self.assertEqual(result['source'],'repli local');self.assertNotIn('text',result)
  self.assertEqual(result['direct_analysis']['failed_stage'],'validation')
  self.assertIn('total_ms',result['direct_analysis']['timings'])

 async def test_unrelated_position_document_is_not_given_to_author(self):
  docs=[{'fen':chess.STARTING_FEN,'title':'Un autre échiquier'}]
  with patch('backend.direct_coach.llm_service.explain',new_callable=AsyncMock,return_value='Après e5, le pion en e5 contrôle d6 et f6.') as author,patch('rag.retriever.references',new_callable=AsyncMock,return_value=docs) as retrieval:
   await coach(board(),QUESTION,'direct','ollama',mock_engine(),agent=CoachAgent())
  self.assertEqual(author.call_args.kwargs['passages'],[])
  retrieval.assert_not_awaited()

