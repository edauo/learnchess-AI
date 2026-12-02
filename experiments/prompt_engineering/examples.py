"""Original teaching demonstrations, independent from the current position."""
EXAMPLES = [
    {
        "id": "move_e4", "category": "move", "style": "direct", "level": "beginner",
        "concepts": ["centre", "developpement", "ouverture"],
        "keywords": ["pourquoi", "coup", "pion", "e4", "interessant"],
        "question": "Depuis la position initiale, que cherche 1. e4 ?",
        "weak": "C’est le meilleur coup, il vaut +0,3.",
        "critique": "Affirme un classement et un score sans recherche, et n’explique aucun mécanisme.",
        "strong": "Ce pion prend de l’espace et surveille d5 et f5. Il dégage aussi la diagonale du fou en f1. "
                  "L’idée réutilisable est de choisir un coup qui aide plusieurs pièces à participer au jeu.",
        "setup": [], "line": ["e4"], "checks": [{"after": 1, "origin": "e4", "targets": ["d5", "f5"]}],
    },
    {
        "id": "move_nf3", "category": "move", "style": "narrative", "level": "beginner",
        "concepts": ["developpement", "activite", "centre"],
        "keywords": ["pourquoi", "coup", "cavalier", "developper", "f3"],
        "question": "Après 1. e4 e5, à quoi sert 2. Nf3 ?",
        "weak": "Le cavalier va de g1 à f3.",
        "critique": "Décrit le trajet en oubliant l’intention.",
        "strong": "Le cavalier sort de son garage avec une mission immédiate, attaquer le pion e5. "
                  "Pendant que les Noirs s’occupent de ce pion, les Blancs font participer une nouvelle pièce. "
                  "Ce tempo a une utilité concrète, même si le coup ne gagne rien à lui seul.",
        "setup": ["e4", "e5"], "line": ["Nf3"], "checks": [{"after": 1, "origin": "f3", "targets": ["e5"]}],
    },
    {
        "id": "error_f3", "category": "error", "style": "analytical", "level": "intermediate",
        "concepts": ["roi", "securite", "developpement"],
        "keywords": ["erreur", "mauvais", "f3", "consequence", "pourquoi"],
        "question": "Après 1. e4 e5 2. f3, pourquoi se méfier de cette poussée ?",
        "weak": "C’est mauvais parce que le moteur baisse l’évaluation.",
        "critique": "La variation de score ne fournit pas de cause.",
        "strong": "Le pion quitte f2 et retire un écran sur la diagonale h4–e1. Les Noirs disposent "
                  "de l’échec Qh4+. Cela ne suffit pas à déclarer la partie perdue. La question à retenir "
                  "est ce que votre poussée découvre autour du roi avant de chercher ce qu’elle défend.",
        "setup": ["e4", "e5", "f3"], "line": ["Qh4+"], "checks": [{"after": 1, "check": True}],
    },
    {
        "id": "tactic_mate", "category": "tactic", "style": "direct", "level": "beginner",
        "concepts": ["mat", "roi", "calcul"],
        "keywords": ["tactique", "menace", "mat", "echec", "perdu"],
        "question": "Après 1. f3 e5 2. g4, que démontre Qh4# ?",
        "weak": "La dame attaque le roi, donc c’est mat.",
        "critique": "Un échec ne constitue pas à lui seul un mat.",
        "strong": "Qh4# donne échec le long de la diagonale ouverte vers e1. Il faut alors vérifier "
                  "les trois portes de sortie, capturer la dame, couper sa ligne ou déplacer le roi. "
                  "Dans cette position précise, aucune réponse légale ne subsiste. C’est ce contrôle qui établit le mat.",
        "setup": ["f3", "e5", "g4"], "line": ["Qh4#"], "checks": [{"after": 1, "mate": True}],
    },
    {
        "id": "strategy_piece", "category": "strategy", "style": "interactive", "level": "intermediate",
        "concepts": ["activite", "plan", "developpement"],
        "keywords": ["plan", "strategie", "piece", "passif", "ameliorer", "fou"],
        "question": "Comment construire un plan quand aucune tactique n’est évidente ?",
        "weak": "Améliore toutes tes pièces et joue au centre.",
        "critique": "Le conseil ne fournit aucun critère pour choisir une action.",
        "strong": "Cherche la pièce qui remplit le moins de tâches utiles. Demande-toi quelle case lui "
                  "donnerait une cible ou une fonction défensive, puis vérifie ce que coûte le trajet. "
                  "Quelle pièce choisirais-tu en premier dans ta position ?",
    },
    {
        "id": "compare_knights", "category": "comparison", "style": "analytical", "level": "beginner",
        "concepts": ["centre", "developpement", "comparaison"],
        "keywords": ["compare", "plutot", "meilleur", "alternative", "cavalier", "difference"],
        "question": "Après 1. e4 e5, comment comparer Nf3 et Nc3 ?",
        "weak": "Nf3 est actif, Nc3 est passif.",
        "critique": "Les adjectifs masquent des fonctions différentes et un classement non démontré.",
        "strong": "Les deux coups développent un cavalier. Nf3 attaque le pion e5, tandis que Nc3 "
                  "défend le pion e4. L’un demande une réaction sur une cible, l’autre renforce un point central. "
                  "Le choix dépend de la suite que vous préparez et des réponses adverses, pas d’une étiquette de passivité.",
        "setup": ["e4", "e5"], "alternatives": ["Nf3", "Nc3"],
        "alternative_checks": [
            {"move": "Nf3", "origin": "f3", "targets": ["e5"]},
            {"move": "Nc3", "origin": "c3", "targets": ["e4"]},
        ],
    },
    {
        "id": "objection_file", "category": "objection", "style": "conversational", "level": "intermediate",
        "concepts": ["colonne", "plan", "tour"],
        "keywords": ["convaincu", "accord", "voulais", "idee", "ouvrir", "tour", "colonne"],
        "question": "Je voulais ouvrir la colonne pour ma tour. Tu oublies mon idée.",
        "weak": "Le moteur préfère un autre coup. Voici la meilleure variante.",
        "critique": "Ignore l’objectif du joueur et déplace la discussion.",
        "strong": "Ouvrir une colonne pour la tour est un objectif cohérent. Examinons le prix de "
                  "l’ouverture et qui pourra utiliser la colonne en premier. Ton idée peut être bonne "
                  "tout en demandant une préparation. Quel échange de pions avais-tu prévu ?",
    },
    {
        "id": "objection_attack", "category": "objection", "style": "humorous", "level": "beginner",
        "concepts": ["attaque", "calcul", "defense"],
        "keywords": ["convaincu", "accord", "attaque", "gagne", "piece", "menace"],
        "question": "Mais j’attaque sa dame, donc mon coup doit gagner !",
        "weak": "Non, tu as tort.",
        "critique": "Le désaccord n’explique pas le point à vérifier.",
        "strong": "Attaquer la dame lui envoie une invitation à bouger, pas encore une facture de "
                  "neuf points ! Elle peut fuir, prendre l’attaquant ou créer une menace plus forte. "
                  "Calculons sa réponse avant de compter le gain.",
    },
    {
        "id": "followup_simple", "category": "followup", "style": "conversational", "level": "beginner",
        "concepts": ["centre", "comprehension"],
        "keywords": ["simplement", "comment", "pourquoi", "explique", "compris", "ca"],
        "question": "Tu viens de parler du contrôle du centre. Explique plus simplement.",
        "weak": "Contrôler le centre est très important.",
        "critique": "Répète l’idée sans réduire son abstraction ni répondre à la relance.",
        "strong": "Cela veut dire rendre les cases du milieu difficiles à utiliser pour l’adversaire. "
                  "Imagine un cavalier en f3, il surveille d4 et e5. Il peut donc gêner une installation "
                  "adverse sans occuper lui-même ces deux cases.",
        "setup": ["e4", "e5", "Nf3"], "line": [],
        "checks": [{"after": 0, "origin": "f3", "targets": ["d4", "e5"]}],
    },
    {
        "id": "concept_pin", "category": "concept", "style": "direct", "level": "beginner",
        "concepts": ["clouage", "tactique", "regle"],
        "keywords": ["clouage", "concept", "definir", "cavalier", "roi", "quoi"],
        "question": "Qu’est-ce qu’un clouage absolu ?",
        "weak": "Une pièce clouée ne peut jamais bouger.",
        "critique": "Le déplacement sur la ligne du clouage ou la capture de l’attaquant peut rester légal.",
        "strong": "Une pièce est clouée au roi quand la déplacer hors de la ligne expose ce roi "
                  "à un échec. Dans l’exemple de la tour e1, du cavalier noir e7 et du roi e8, "
                  "le cavalier ne peut pas quitter cette ligne. Pour une autre pièce clouée, vérifie "
                  "aussi si elle peut se déplacer le long de la ligne ou prendre l’attaquant.",
        "fen": "4k3/4n3/8/8/8/8/8/K3R3 w - - 0 1",
        "line": [], "checks": [{"after": 0, "pinned": "e7"}],
    },
    {
        "id": "socratic_scan", "category": "socratic", "style": "interactive", "level": "beginner",
        "concepts": ["calcul", "menace", "indice"],
        "keywords": ["indice", "solution", "guide", "cherche", "sans", "reflechir"],
        "question": "Donne-moi un indice sans la solution.",
        "weak": "Le meilleur coup est celui qui gagne la dame.",
        "critique": "Révèle une partie de la solution et suppose un gain non établi.",
        "strong": "Avant de choisir ton coup, quelles réponses adverses te forceraient à changer "
                  "de plan ? Commence par les échecs et les prises possibles.",
    },
    {
        "id": "analogy_rook", "category": "analogy", "style": "narrative", "level": "beginner",
        "concepts": ["colonne", "activite", "tour", "plan"],
        "keywords": ["tour", "colonne", "image", "analogie", "simplement", "comprendre"],
        "question": "Pourquoi cherche-t-on une colonne ouverte pour une tour ?",
        "weak": "Les tours aiment les colonnes ouvertes.",
        "critique": "L’image n’explique ni le mouvement ni l’utilité de la pièce.",
        "strong": "Une tour derrière des pions, c’est un véhicule derrière une barrière. Ouvrir "
                  "une colonne lui donne un passage vers des cases et des cibles. Mais le passage "
                  "sert aussi à la tour adverse. Il faut donc vérifier qui pourra l’occuper et s’y maintenir.",
    },
]
