import re
from dataclasses import dataclass

import chess


WEAKNESS = re.compile(r"\b(?:failles?|faiblesses?|vulnerabilite|weakness(?:es)?)\b")
PLAN = re.compile(r"\b(?:quel plan|quels plans|quel serait.{0,12}plan|what plan|strategy for)\b")
COMPARISON = re.compile(r"\b(?:compare|comparaison|plutot que|versus|vs|ou)\b|"
                        r"\b(?:plus|moins) .{0,32}\bque\b")
CONSEQUENCE = re.compile(r"que se passe.t.il|si je joue|what (?:happens|if)")
ALTERNATIVE = re.compile(r"\b(?:alternatives?|autre coup|instead)\b")
DETAIL = re.compile(r"en detail|approfond|in detail|step by step")
FOLLOWUP = re.compile(r"^(?:et (?:pour les (?:blancs|noirs)|pourquoi)|pourquoi|and why|why)[ ?!.]*$")


@dataclass(frozen=True)
class AnalysisIntent:
    kind: str
    side: chess.Color
    detail: bool
    explicit_side: bool


def analysis_intent(text, turn, kind=""):
    colors = set(re.findall(r"\b(blancs?|noirs?|white|black)\b", text))
    white = bool(colors & {"blanc", "blancs", "white"})
    black = bool(colors & {"noir", "noirs", "black"})
    side = white if white != black else turn
    if WEAKNESS.search(text):
        kind = "weakness"
    elif PLAN.search(text):
        kind = "plan"
    elif kind in ("move", "line") and COMPARISON.search(text):
        kind = "comparison"
    elif kind == "move" and CONSEQUENCE.search(text):
        kind = "consequence"
    elif ALTERNATIVE.search(text):
        kind = "alternative"
    return AnalysisIntent(kind, side, bool(DETAIL.search(text)), white != black)
