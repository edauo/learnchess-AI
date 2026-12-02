"""Deterministic evidence acquisition for a single explicit Stockfish move question."""
import asyncio
import re
import chess
from time import perf_counter
from . import llm_service
from .coach_tools import CoachTools, ToolError
from .coach_diagnostics import event
from .stockfish_service import EngineUnavailable
from .response_validator import SelectionRejected
from rag.retriever import attribution


def explicit_move(board, question, mode):
    from .coach_orchestrator import normalize_san, normalized, guided_mode
    from .chess_analysis import question_moves, parse_line
    text = normalized(question)
    if guided_mode(text, mode) or board.is_game_over():
        return None
    # Only an explicit engine-ranking explanation has a fully known tool plan.
    # Comparisons, variations, counterfactuals and strategic investigations stay dynamic.
    if not re.search(r'stockfish|meilleur coup|best move', text) or re.search(
            r'compar|variante|et si|what if|sacrif|menace|plan|alternative|plutot|\bou\b', text):
        return None
    tokens = question_moves(normalize_san(question))
    if len(tokens) != 1:
        return None
    try:
        return parse_line(board,tokens)[0]
    except ValueError:
        return None


async def answer(board, move, question, provider, engine, *, history=(), profile=None, player=None):
    from .conversational_coach import Conversation
    turn=Conversation(board,question,'direct',history,profile=profile,player=player)
    tools=CoachTools(board,engine,normalize=lambda x:x,searches=2)
    timings={}; started=perf_counter(); phase='analysis'
    event('coach.direct_route',move=move.uci(),reason='explicit_stockfish_candidate')
    try:
        async with asyncio.timeout(35):
            tick=perf_counter()
            result=await tools.call('analyze_candidate_move',{'move':move.uci()})
            timings['tools_ms']=round((perf_counter()-tick)*1000)
            rows=tools.evidence.rows
            from .chess_analysis import PIECES, color_name
            prompt_rows={key:{field:(value[:1] if field in ('line','events') else value) for field,value in row.items() if field in ('kind','fen','line','events','scope','rank','score_white','score_statement','depth')} for key,row in rows.items()}
            if not result.get('legal'):
                raise ToolError('direct_candidate_invalid')
            after=board.copy();after.push(move)
            context={'intent':'direct_candidate','mode':'direct','fen':board.fen(),
                     'coups_demandes':[board.san(move)],'preuves':prompt_rows,'resultat_candidat':result,
                     'identite_coup':{'piece':PIECES[board.piece_type_at(move.from_square)],'camp':color_name(board.turn),
                                      'depart':chess.square_name(move.from_square),'arrivee':chess.square_name(move.to_square),
                                      'capture':board.is_capture(move),'donne_echec':board.gives_check(move),
                                      'cases_controlees_apres':[chess.square_name(sq) for sq in after.attacks(move.to_square)]},
                     'fait_central': rows[result['preuves'][0]].get('events',[])[:1],
                     'echanges_recents':history,'preferences':profile or {},
                     'consigne': 'Explique le mécanisme du coup demandé à partir des preuves, sans inventer de gain ni de suite forcée. '
                     'Ne confonds pas la pièce du coup demandé avec celles des réponses adverses. Ne décris pas de gain ou de mat absent des preuves. '
                     'Ne confirme meilleur que si le candidat correspond au premier choix de la recherche libre. '
                     'Une évaluation négative côté Blancs favorise les Noirs. Rédige librement, de façon concise sans demande de détail.'}
            # The deterministic request needs no documentary search. In
            # particular, examples from another FEN cannot support this move.
            # Questions requiring theory/research retain the dynamic RAG path.
            docs=[]
            repair=None
            for attempt in range(2):
                phase='correction' if attempt else 'generation';tick=perf_counter()
                generated=await llm_service.explain(provider,question,analysis_context=context,passages=docs,repair=repair)
                timings[phase+'_ms']=round((perf_counter()-tick)*1000)
                event('coach.direct_stage',stage=phase,duration_ms=timings[phase+'_ms'])
                phase='validation';tick=perf_counter()
                try:
                    text=turn.validate(generated,rows)
                except SelectionRejected as error:
                    timings['validation_ms']=timings.get('validation_ms',0)+round((perf_counter()-tick)*1000)
                    event('coach.direct_validation',accepted=False,rule=error.rule,attempt=attempt+1,
                          duration_ms=round((perf_counter()-tick)*1000))
                    repair=error
                    if attempt:raise
                else:
                    timings['validation_ms']=timings.get('validation_ms',0)+round((perf_counter()-tick)*1000)
                    timings['total_ms']=round((perf_counter()-started)*1000)
                    event('coach.direct_validation',accepted=True,attempt=attempt+1,**timings)
                    return {'source':provider,'text':text,'references':attribution(docs),'_evidence':rows,
                            'direct_analysis':{'move':move.uci(),'timings':timings,'searches':len(tools.searches)},
                            'validation':{'status':'checked','scope':'recognized_deterministic_claims','complete':False}}
    except (ToolError, EngineUnavailable, llm_service.LLMUnavailable, SelectionRejected, TimeoutError) as error:
        reason=getattr(error,'rule',None) or getattr(error,'reason',None) or ('DirectTimeout' if isinstance(error,TimeoutError) else str(error))
        event('coach.direct_failure',stage=phase,reason=reason,duration_ms=round((perf_counter()-started)*1000))
        timings['total_ms']=round((perf_counter()-started)*1000)
        # Technical failure only; never replace an unvalidated authoring turn
        # with a Python chess lesson.
        return {'source':'repli local','fallback_reason':reason,
                'direct_analysis':{'move':move.uci(),'failed_stage':phase,'reason':reason,
                                   'timings':timings,'searches':len(tools.searches)}}
