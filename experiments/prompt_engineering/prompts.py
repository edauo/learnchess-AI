"""Capture unmodified production prompt builders in an isolated CLI process."""
from copy import deepcopy
from unittest.mock import AsyncMock, patch

from backend import llm_service
from .examples import EXAMPLES
from .selector import select

CONFIGURATIONS = ("A", "B", "C", "D", "E")
PEDAGOGY = (
    "Aide le joueur à comprendre ce qui motive une décision. Relie les observations aux intentions, "
    "aux conséquences et à une intuition qu’il pourra réutiliser. Tiens compte de son niveau et de "
    "ce qu’il cherche à comprendre dans la conversation. Une narration vivante, une analogie ou "
    "un humour léger peuvent servir l’explication quand ils sont appropriés. Un désaccord peut "
    "être argumenté avec respect. La structure, la longueur et le ton de la réponse restent libres."
)
FIXED_IDS = ("move_nf3", "objection_file", "socratic_scan")


def production_context(scenario):
    if scenario["mode"] == "guided":
        return {
            "mode": "guided", "fen": scenario["fen"], "side_to_move": scenario["side_to_move"],
            "intent": scenario["category"], "niveau_indice": 2,
            "piste_sans_solution": "Vérifiez les réponses les plus contraignantes avant de choisir.",
        }
    return {
        "mode": scenario["mode"], "intent": scenario["category"], "fen": scenario["fen"],
        "displayed_fen": scenario["fen"], "side_to_move": scenario["side_to_move"],
        "coups_recents": scenario["recent_moves"], "coups_demandes": scenario["candidates"],
        "echanges_recents": scenario["history"], "preuves": scenario["evidence"],
        "camp_joueur": scenario.get("player"), "niveau_joueur": scenario.get("level"),
    }


async def build(scenario, configuration, provider):
    if configuration not in CONFIGURATIONS:
        raise ValueError("configuration_unknown")
    if configuration == "E":
        from .examples_two_pass import select_for_editor
        from .two_pass import plan_prompt
        return plan_prompt(scenario), [row["id"] for row in select_for_editor(scenario)]
    # Production modules and files are never edited. This short capture runs
    # synchronously in the lab process, separately from the application's server.
    with patch.object(llm_service, "complete", new_callable=AsyncMock) as capture:
        if scenario["general"]:
            await llm_service.discuss(provider, scenario["question"], scenario["history"][-1]["question"]
                                      if scenario["history"] else "", guided=scenario["mode"] == "guided",
                                      passages=scenario["rag"], history=scenario["history"])
        else:
            await llm_service.explain(provider, scenario["question"], analysis_context=production_context(scenario),
                                      passages=() if scenario["mode"] == "guided" else scenario["rag"])
    messages = deepcopy(capture.await_args.args[1])
    selected = []
    if configuration != "A":
        messages.insert(1, {"role": "system", "content": PEDAGOGY})
    if configuration == "C":
        selected = [row for key in FIXED_IDS for row in EXAMPLES if row["id"] == key]
    elif configuration == "D":
        selected = select(scenario)
    if selected:
        import json
        examples = [{key: row[key] for key in ("id", "question", "weak", "critique", "strong", "style")}
                    for row in selected]
        messages.insert(2, {
            "role": "system",
            "content": "Les démonstrations suivantes illustrent des choix de rédaction. Leurs positions "
                       "et leurs faits sont indépendants de la partie actuelle. Elles ne constituent "
                       "jamais des preuves sur cette position. Elles n’imposent aucun plan de réponse.",
        })
        messages.insert(3, {"role": "user", "content": json.dumps({"demonstrations": examples}, ensure_ascii=False)})
    return messages, [row["id"] for row in selected]
