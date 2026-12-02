"""Annotations for E only. The A-D demonstrations remain byte-for-byte intact."""
from copy import deepcopy

from .examples import EXAMPLES
from .selector import select

TEACHING = {
    "move_e4": ("Relier un coup à plusieurs fonctions.", "Réponse directe, principe transférable."),
    "move_nf3": ("Relier développement et cible immédiate.", "Image du garage, puis fonction concrète."),
    "error_f3": ("Montrer le changement autour du roi avant de juger.", "Cause et conséquence, incertitude explicite."),
    "tactic_mate": ("Vérifier les défenses avant d’annoncer un mat.", "Parcours des possibilités de réponse."),
    "strategy_piece": ("Faire choisir une tâche utile.", "Questionnement guidé et critères de décision."),
    "compare_knights": ("Comparer les fonctions plutôt que les adjectifs.", "Contraste entre deux objectifs."),
    "objection_file": ("Reconnaître l’intention puis examiner le prix.", "Reformulation de l’objectif du joueur."),
    "objection_attack": ("Distinguer attaquer et gagner.", "Humour bref, puis recherche d’une réponse adverse."),
    "followup_simple": ("Réduire l’abstraction en reprenant le sujet.", "Exemple concret lié à la relance."),
    "concept_pin": ("Donner une définition avec ses exceptions.", "Contraste entre règle et généralisation abusive."),
    "socratic_scan": ("Proposer une vérification sans divulguer.", "Questionnement socratique."),
    "analogy_rook": ("Expliquer une propriété du mouvement par une image.", "Analogie de la barrière, puis limite de l’image."),
}


def annotated_library():
    annotated = []
    for example in EXAMPLES:
        row = deepcopy(example)
        reasoning, narration = TEACHING[row["id"]]
        row["position_facts"] = {
            "scope": "exemple_independant",
            "setup": row.get("setup", []), "fen": row.get("fen"),
            "line": row.get("line", []), "checks": row.get("checks", []),
            "alternatives": row.get("alternative_checks", []),
        }
        row["teaching_reasoning"] = reasoning
        row["narration_technique"] = narration
        row["communication_errors"] = row["critique"]
        annotated.append(row)
    return annotated


def select_for_editor(scenario):
    candidates = select(scenario, limit=12, library=annotated_library())
    selected = []
    for row in candidates:
        if any(row["category"] == chosen["category"] or row["style"] == chosen["style"] for chosen in selected):
            continue
        selected.append(row)
        if len(selected) == 3:
            break
    return selected
