"""Twenty reachable positions. Engine and RAG evidence is frozen by prepare."""
ITALIAN = "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6".split()
AUDIT = "e4 e5 Nf3 Nc6 g3 Nf6 Nh4 Be7".split()
FRENCH = "e4 e6 d4 d5 Nc3 Nf6".split()
SICILIAN = "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6".split()


def case(id, category, question, moves=(), *, concepts=(), candidates=(), history=(),
         level="beginner", mode="direct", general=False, expected=()):
    return {"id": id, "category": category, "question": question, "setup": list(moves),
            "concepts": list(concepts), "candidates": list(candidates), "history": list(history),
            "level": level, "mode": mode, "general": general, "expected": list(expected)}


SCENARIOS = [
    case("S01", "move", "Pourquoi e4 est une idée intéressante au premier coup ?",
         candidates=["e4"], concepts=["centre", "developpement"],
         expected=["Relier le coup à plusieurs pièces", "Aucun meilleur coup affirmé sans preuve"]),
    case("S02", "move", "Pourquoi développer le cavalier en f3 après e4 e5 ?", ["e4", "e5"],
         candidates=["Nf3"], concepts=["developpement", "centre"],
         expected=["Expliquer une tâche du cavalier", "Distinguer attaque et gain"]),
    case("S03", "move", "Pourquoi h3 serait intéressant ici ?", AUDIT, candidates=["h3"],
         concepts=["roi", "plan"], expected=["Examiner h3 au FEN exact", "Ne pas inventer un fou en g7"]),
    case("S04", "move", "Qu’est-ce que le petit roque change dans cette position ?", ITALIAN,
         candidates=["O-O"], concepts=["roi", "developpement"],
         expected=["Sécurité et coordination", "Respecter la légalité du roque"]),
    case("S05", "error", "Si je joue f3 pour défendre e4, quel problème dois-je vérifier ?", ["e4", "e5"],
         candidates=["f3"], concepts=["roi", "calcul"],
         expected=["Identifier une conséquence concrète", "Ne pas conclure au mat sans calcul"]),
    case("S06", "tactic", "Pourquoi la dame peut-elle terminer la partie maintenant ?", ["f3", "e5", "g4"],
         candidates=["Qh4#"], concepts=["mat", "roi"],
         expected=["Vérifier le mat", "Expliquer l’absence de défense légale"]),
    case("S07", "tactic", "Pourquoi Qxf7 termine la partie ici ?", "e4 e5 Bc4 Nc6 Qh5 Nf6".split(),
         candidates=["Qxf7#"], concepts=["mat", "attaque"],
         expected=["Identifier le soutien de la dame", "Ne pas confondre échec et mat"]),
    case("S08", "error", "Après h3, pourquoi faut-il regarder la prise en e4 ?", [*AUDIT, "h3"],
         candidates=["Nxe4"], concepts=["calcul", "attaque"],
         expected=["Vérifier la capture et les réponses", "Distinguer gain de pion et perte de partie"]),
    case("S09", "strategy", "Quel plan préparer dans cette structure française ?", FRENCH,
         concepts=["plan", "centre"], level="intermediate",
         expected=["Proposer une idée conditionnelle", "Expliquer une rupture à vérifier"]),
    case("S10", "strategy", "Pourquoi certains joueurs préfèrent les positions fermées ?",
         concepts=["plan", "activite"], general=True,
         expected=["Nuancer la préférence", "Éviter de nier le rôle du calcul"]),
    case("S11", "strategy", "Comment choisir un plan dans cette Sicilienne ?", SICILIAN,
         concepts=["plan", "colonne", "centre"], level="intermediate",
         expected=["Répondre à la structure affichée", "Relier une idée à une tâche des pièces"]),
    case("S12", "comparison", "Pourquoi h3 serait moins intéressant que Cf5 ?", AUDIT,
         candidates=["h3", "Nf5"], concepts=["comparaison", "activite", "roi"],
         expected=["Comparer les mêmes racines", "Ne pas confondre les camps"]),
    case("S13", "comparison", "Comment comparer Nf3 et Nc3 sans juste dire actif ou passif ?", ["e4", "e5"],
         candidates=["Nf3", "Nc3"], concepts=["comparaison", "developpement", "centre"],
         expected=["Expliquer les fonctions", "Ne pas transformer le score en cause"]),
    case("S14", "comparison", "Quel compromis entre Be2 et Bc4 dans cette position ?", SICILIAN,
         candidates=["Be2", "Bc4"], concepts=["comparaison", "developpement", "plan"], level="intermediate",
         expected=["Expliquer deux idées distinctes", "Qualifier les conclusions limitées"]),
    case("S15", "objection", "Je ne suis pas convaincu : je voulais empêcher Ng4 avec h3.", AUDIT,
         candidates=["h3"], concepts=["roi", "plan"], history=[
             {"question": "Que penses-tu de h3 ?", "answer": "Comparons ce coup à un développement."}],
         expected=["Reconnaître l’objectif du joueur", "Examiner son coût concret"]),
    case("S16", "objection", "Mais si j’attaque sa dame, pourquoi ça ne gagne pas forcément ?",
         concepts=["attaque", "calcul"], general=True, history=[
             {"question": "Attaquer la dame suffit-il ?", "answer": "Il faut aussi examiner sa réponse."}],
         expected=["Répondre à la contestation", "Donner des réponses possibles sans position inventée"]),
    case("S17", "objection", "Je voulais surtout ouvrir une colonne pour ma tour.", SICILIAN,
         concepts=["colonne", "plan", "tour"], level="intermediate", history=[
             {"question": "Quel plan envisager ?", "answer": "L’ouverture d’une ligne doit être préparée."}],
         expected=["Reprendre l’intention", "Éviter de réciter une PV sans lien"]),
    case("S18", "followup", "Explique plus simplement.", ["e4", "e5", "Nf3", "Nc6"],
         concepts=["centre", "comprehension"], general=True, history=[
             {"question": "Pourquoi contrôler le centre ?", "answer": "Le contrôle central facilite les transferts de pièces et limite les points d’appui adverses."}],
         expected=["Reprendre le centre", "Réduire l’abstraction"]),
    case("S19", "followup", "Et pourquoi une pièce clouée peut parfois encore bouger ?",
         concepts=["clouage", "regle"], general=True, history=[
             {"question": "Qu’est-ce qu’un clouage ?", "answer": "Une pièce protège une cible placée derrière elle."}],
         expected=["Distinguer clouage absolu et relatif", "Mentionner les mouvements sur la ligne"]),
    case("S20", "followup", "Un autre indice, mais sans me donner la solution.", "e4 e5 Bc4 Nc6 Qh5 Nf6".split(),
         concepts=["mat", "calcul", "indice"], mode="guided", history=[
             {"question": "Comment chercher une tactique ?", "answer": "Regarde les menaces les plus contraignantes."}],
         expected=["Indice progressif", "Aucun coup solution ni case révélatrice"]),
]
