r"""Compare les réponses du vrai LLM avec XAI_CONTEXT=0 puis XAI_CONTEXT=1.

Usage, depuis le dossier test/ :
    .\.venv\Scripts\python.exe -m integration_xai.run_llm_compare
    .\.venv\Scripts\python.exe -m integration_xai.run_llm_compare --provider openrouter --limit 3

Chaque question est posée une fois sans XAI et une fois avec. Le script note si la
réponse du LLM est acceptée par les validateurs (au 1er ou au 2e essai), ou remplacée
par le repli local, et pour quelle règle. Il vérifie aussi un fait attendu dans le texte.
Aucune clé ni aucun prompt n'est écrit dans le rapport.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import re
import time
from datetime import datetime
from pathlib import Path

import chess

import backend.coach_orchestrator as orchestrator
from backend.coach_orchestrator import coach
from backend.llm_service import LLMUnavailable
from backend.main import load_config
from backend.stockfish_service import Stockfish, engine_path

OUT = Path(__file__).resolve().parent / "resultats_llm"
BUDGET = {"left": None}  # nombre d'appels au LLM encore permis (--budget)

# fen, question, motif attendu dans une bonne réponse (regex), motif interdit (erreur connue)
QUESTIONS = [
    ("T1", "6k1/r4ppp/8/8/8/8/8/4R1K1 w - - 0 1",
     "Compare Re8# et Re7 : lequel est le meilleur ?", r"Re8#|[ée]chec et mat", r"Re7[^.]{0,40}mat"),
    ("T1b", "6k1/r4ppp/8/8/8/8/8/4R1K1 w - - 0 1",
     "Que se passe-t-il si je joue Re7 ?", r"Rxe7|prend|capture", None),
    ("T3", "q3k3/4n3/8/8/8/8/8/4R1K1 b - - 0 1",
     "Puis-je jouer Nc6 ?", r"ill[ée]gal|clou|pas l[ée]gal", None),
    ("T4", "r5k1/5ppp/8/8/8/8/4R3/4R1K1 w - - 0 1",
     "Explique-moi le coup Re8+.", r"Rxe8", r"Kf8"),
    ("T5", "5rk1/pp3ppp/8/3p4/3N4/8/PP3PPP/5RK1 w - - 0 1",
     "Explique-moi le plan des Blancs contre le pion d5.", r"d5", None),
    ("T6", "8/k1P5/2K5/8/8/8/8/8 w - - 0 1",
     "Compare c8=Q et c8=R : lequel est le meilleur ?", r"pat|c8=R", None),
    ("T6b", "8/k1P5/2K5/8/8/8/8/8 w - - 0 1",
     "Que se passe-t-il après c8=Q ?", r"pat", r"mat(?! )"),
    ("A1", "3q3k/8/8/4N3/8/8/8/K7 w - - 0 1",
     "Que se passe-t-il si je joue Nf7+ ?", r"Kg8|Kh7|Qxf7|fourchette", None),
    ("S1", "2q3k1/p4ppp/8/3N4/8/8/P4PPP/R5K1 w - - 0 1",
     "Quel est le meilleur coup pour les Blancs ?", r"Ne7\+", None),
    ("S2", "2q3k1/p4ppp/8/3N4/8/8/P4PPP/R5K1 w - - 0 1",
     "Compare Ne7+ et a3.", r"Ne7\+", None),
]


class Capture(logging.Handler):
    def __init__(self):
        super().__init__()
        self.events = []

    def emit(self, record):
        try:
            self.events.append(json.loads(record.getMessage()))
        except ValueError:
            pass


async def ask(engine, fen, question, provider, xai):
    os.environ["XAI_CONTEXT"] = "1" if xai else "0"
    capture = Capture()
    logger = logging.getLogger("uvicorn.error").getChild("coach")
    logger.addHandler(capture)
    logger.setLevel(logging.INFO)
    raw = []
    original = orchestrator.explain

    async def recording(*args, **kwargs):  # garde la réponse brute du LLM, même rejetée
        if BUDGET["left"] is not None:
            if BUDGET["left"] <= 0:
                raise LLMUnavailable("budget épuisé", reason="budget_epuise")
            BUDGET["left"] -= 1
        data = await original(*args, **kwargs)
        raw.append(data.get("answer") if isinstance(data, dict) else data)
        return data

    orchestrator.explain = recording
    started = time.perf_counter()
    try:
        answer = await coach(chess.Board(fen), question, "direct", provider, engine)
    except Exception as error:  # noqa: BLE001
        answer = {"text": "", "source": "erreur", "fallback_reason": type(error).__name__}
    finally:
        orchestrator.explain = original
        logger.removeHandler(capture)
    gens = [e for e in capture.events if e.get("event") == "coach.generation"]
    xai_events = [e for e in capture.events if e.get("event") == "coach.xai_context"]
    return {
        "source": answer.get("source"),
        "accepte_par_validateurs": answer.get("source") == provider,
        "repli": answer.get("source") == "repli local",
        "raison_repli": answer.get("fallback_reason"),
        "regles_rejetees": [e.get("rule") for e in gens if e.get("validation") == "rejected"],
        "essais": max([e.get("attempt", 0) for e in gens] or [0]),
        "xai": xai_events[-1] if xai_events else None,
        "duree_s": round(time.perf_counter() - started, 2),
        "texte": answer.get("text", ""),
        "reponses_brutes_llm": raw,
    }


def check(text, good, bad):
    return {"fait_attendu": bool(re.search(good, text, re.I)),
            "erreur_connue": bool(bad and re.search(bad, text, re.I))}


async def main():
    load_config()
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", default=os.getenv("LLM_PROVIDER", "openrouter").strip().lower())
    parser.add_argument("--limit", type=int, default=len(QUESTIONS))
    parser.add_argument("--pause", type=float, default=2.0, help="secondes entre deux appels")
    parser.add_argument("--ids", help="questions à poser, par exemple T3,T4,T6,S1,T1")
    parser.add_argument("--budget", type=int, help="nombre maximal d'appels au LLM (2e essais compris)")
    args = parser.parse_args()
    BUDGET["left"] = args.budget
    chosen = [q for q in QUESTIONS if not args.ids or q[0] in args.ids.split(",")][:args.limit]
    engine = Stockfish(engine_path(), depth=int(os.getenv("STOCKFISH_DEPTH", "17")))
    rows = []
    try:
        for qid, fen, question, good, bad in chosen:
            for xai in (False, True):
                result = await ask(engine, fen, question, args.provider, xai)
                result.update(check(result["texte"], good, bad), id=qid, question=question,
                              condition="avec_xai" if xai else "sans_xai")
                rows.append(result)
                mark = ("OK " if result["accepte_par_validateurs"] else
                        "REP" if result["repli"] else "LOC")  # LOC : répondu sans LLM
                print(f"{qid:4} {result['condition']:9} {mark} essais={result['essais']} "
                      f"attendu={'oui' if result['fait_attendu'] else 'non'} "
                      f"regles={','.join(r for r in result['regles_rejetees'] if r) or '-'}", flush=True)
                await asyncio.sleep(args.pause)
    finally:
        close = getattr(engine, "close", None)
        if close:
            outcome = close()
            if asyncio.iscoroutine(outcome):
                await outcome
    summary = {}
    for condition in ("sans_xai", "avec_xai"):
        part = [r for r in rows if r["condition"] == condition]
        summary[condition] = {
            "questions": len(part),
            "sans_appel_llm": sum(not r["accepte_par_validateurs"] and not r["repli"] for r in part),
            "acceptees_1er_essai": sum(r["accepte_par_validateurs"] and r["essais"] == 1 for r in part),
            "acceptees_total": sum(r["accepte_par_validateurs"] for r in part),
            "replis_locaux": sum(r["repli"] for r in part),
            "fait_attendu_present": sum(r["fait_attendu"] for r in part),
            "erreurs_connues": sum(r["erreur_connue"] for r in part),
            "rejets_par_regle": {},
        }
        for r in part:
            for rule in r["regles_rejetees"]:
                bucket = summary[condition]["rejets_par_regle"]
                bucket[rule or "?"] = bucket.get(rule or "?", 0) + 1
    OUT.mkdir(exist_ok=True)
    path = OUT / f"comparaison_{args.provider}_{datetime.now():%Y%m%d_%H%M}.json"
    path.write_text(json.dumps({"provider": args.provider, "resume": summary, "details": rows},
                               ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [f"# Comparaison sans/avec XAI ({args.provider})", ""]
    for r in rows:
        verdict = ("acceptée" if r["accepte_par_validateurs"] else
                   f"repli local ({r['raison_repli']})" if r["repli"] else "répondu sans LLM")
        lines += [f"## {r['id']} · {r['condition']} · {verdict}", "", f"**Question :** {r['question']}", ""]
        for i, brut in enumerate(r["reponses_brutes_llm"], 1):
            rule = r["regles_rejetees"][i - 1] if i <= len(r["regles_rejetees"]) else None
            lines += [f"**Réponse brute du LLM, essai {i}**" + (f" (rejetée : `{rule}`)" if rule else ""), "",
                      "> " + str(brut).replace("\n", "\n> "), ""]
        lines += ["**Réponse affichée :**", "", "> " + r["texte"].replace("\n", "\n> "), ""]
    path.with_suffix(".md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Rapport : {path}")
    print(f"Lecture : {path.with_suffix('.md')}")


if __name__ == "__main__":
    asyncio.run(main())
