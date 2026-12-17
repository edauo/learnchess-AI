"""Contexte vérifié XAI-Stockfish, en amont du coach (désactivé par défaut).

Activé seulement si XAI_CONTEXT=1. En cas d'absence du module ou d'erreur, le coach
continue exactement comme avant : cette étape ne peut qu'ajouter des preuves.
"""
import os

from .coach_diagnostics import event


def enabled():
    return os.getenv("XAI_CONTEXT", "").strip() == "1"


def verified_facts(source, question, candidates, evidence, *, limit=12):
    """Ajoute les lignes vérifiées par XAI à evidence et renvoie les faits en français."""
    if not enabled() or evidence is None:
        return None
    try:
        from integration_xai.adapter import load_xai, to_evidence
        ContextRequest, build_context, _engine, _folder = load_xai()
        from xai.context_renderer import statements
        moves = [getattr(move, "uci", lambda m=move: str(m))() for move in candidates][:2]
        request = ContextRequest(
            mode="verified_only", fen=source.fen(), candidates=moves,
            questions=[question[:8000]] if question and question.strip() else [], language="fr",
        )
        context = build_context(request, None)
        before = len(evidence.rows)
        to_evidence(context, evidence)
        facts = [row.text for row in statements(context)][:limit]
        event("coach.xai_context", status="ok", facts=len(facts), lines=len(evidence.rows) - before)
        return facts
    except Exception as error:  # le coach ne dépend jamais de ce module
        event("coach.xai_context", status="error", error=type(error).__name__)
        return None
