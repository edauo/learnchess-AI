"""Stable lexical selection of writing demonstrations."""
import re
import unicodedata

from .examples import EXAMPLES

ALIASES = {
    "poussee": "pion", "pions": "pion", "cavaliers": "cavalier", "tours": "tour",
    "fous": "fou", "attaquer": "attaque", "tactiques": "tactique",
    "strategique": "strategie", "developpement": "developpement",
    "simplifier": "simplement", "simplifie": "simplement",
}
STOP = set("le la les un une des du de au aux je tu il elle est et ou que qui pour pas dans avec pourquoi comment cette ce mon ma mes".split())


def terms(text):
    normalized = "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c))
    return {ALIASES.get(token, token) for token in re.findall(r"[a-z0-9]+", normalized) if token not in STOP}


def select(scenario, *, limit=3, library=EXAMPLES):
    question = terms(scenario["question"])
    concepts = set(scenario["concepts"])
    history = terms(" ".join(turn["question"] for turn in scenario.get("history", ())))
    scored = []
    for example in library:
        # Matching learner level alone never makes a demonstration relevant.
        shared_concepts = concepts & set(example["concepts"])
        direct = question & set(example["keywords"])
        same_kind = scenario["category"] == example["category"]
        if scenario["mode"] == "guided":
            same_kind = example["category"] == "socratic"
        semantic = 4 * len(shared_concepts) + 2 * len(direct) + 5 * same_kind
        if semantic < 4:
            continue
        score = semantic + .25 * len(history & set(example["keywords"]))
        score += .5 * (scenario.get("level") == example["level"])
        scored.append((score, example))
    chosen = []
    while scored and len(chosen) < limit:
        ranked = []
        for score, example in scored:
            penalty = 2 * sum(row["style"] == example["style"] for row in chosen)
            penalty += 3 * sum(row["category"] == example["category"] for row in chosen)
            ranked.append((score - penalty, example["id"], example))
        ranked.sort(key=lambda row: (-row[0], row[1]))
        best, _, example = ranked[0]
        if best < 4:
            break
        chosen.append(example)
        scored = [(score, row) for score, row in scored if row["id"] != example["id"]]
    return chosen
