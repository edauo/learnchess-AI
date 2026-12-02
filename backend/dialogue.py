import re

import chess

from .chess_analysis import color_name

CENTER = re.compile(r"\b(?:centre|center|centrales?|centraux|central)\b|\b(?:d4|e4|d5|e5)\b.*\b(?:d4|e4|d5|e5)\b")
PIN = re.compile(r"clou\w*|\bpins?\b|\bpinned\b")
BOARD_FOLLOWUP = re.compile(r"^(?:et |and )?(?:dans|sur|in|on) (?:ma |cette |mon |my |this |the )?(?:position|echiquier|board)\b")
FOLLOWUP_FORM = re.compile(
    r"^(?:et )?(?:comment|pourquoi|how|why)(?:\s+(?:faire|exactement|est.ce important|ca|so))?[ ?.!,]*$"
    r"|^(?:donne|montre|explique|developpe|peux.tu|give|show|explain|could you).{0,55}"
    r"(?:un exemple|davantage|plus en detail|an example|further|more)[ ?.!,]*$"
)
EXAMPLE = re.compile(r"exemple|example")
WHY = re.compile(r"^(?:et )?(?:pourquoi|why)")


def teaching_goal(text):
    if EXAMPLE.search(text):
        return "Donne un exemple concret qui illustre le sujet. Explique le rôle de chaque pièce citée."
    if WHY.search(text):
        return "Explique la cause ou l’intérêt du principe demandé avec une conséquence concrète."
    if re.search(r"comment|how", text):
        return "Donne une démarche que le joueur peut appliquer, avec un exemple concret et une vérification à faire."
    return "Réponds à la demande précise et approfondis le point visé."


def topic(text):
    if PIN.search(text):
        return "pins"
    if CENTER.search(text):
        return "center_control"
    return None


def previous_topic(text, history, fallback, normalize):
    if not (FOLLOWUP_FORM.search(text) or BOARD_FOLLOWUP.search(text)):
        return ""
    for turn in reversed(history):
        prior = normalize(turn["question"])
        if not FOLLOWUP_FORM.search(prior) and not BOARD_FOLLOWUP.search(prior):
            return turn["question"]
    return fallback if fallback and not FOLLOWUP_FORM.search(normalize(fallback)) else ""


def local_explanation(concept, text):
    if concept == "center_control":
        if WHY.search(text):
            return ("Contrôler le centre donne plus de choix à vos pièces et réduit les cases où l’adversaire peut "
                    "s’installer. Un cavalier en f3, par exemple, surveille d4 et e5. Vous pouvez ainsi contester "
                    "un pion adverse sans devoir occuper chaque case du centre.")
        if EXAMPLE.search(text):
            return ("Depuis la position de départ, 1. e4 e5 2. Nf3 est un exemple. Le pion blanc en e4 "
                    "contrôle d5, tandis que le cavalier contrôle d4 et attaque le pion noir en e5. "
                    "Deux pièces se partagent ainsi le contrôle des cases centrales.")
        if re.fullmatch(r"comment[ ?!.]*", text):
            return ("Prenez d4 comme cible. Placez par exemple un cavalier en f3 pour contrôler d4, "
                    "puis vérifiez si un pion peut avancer sur cette case avec son soutien. Si la poussée "
                    "perd un pion ou ouvre une ligne dangereuse, gardez le contrôle à distance.")
        return ("Commencez par choisir une case centrale que vous voulez occuper ou empêcher l’adversaire d’occuper. "
                "Par exemple, e4 contrôle d5. Développez ensuite une pièce qui agit sur une autre case centrale "
                "ou soutient une poussée. Un cavalier en f3 contrôle d4 et e5. Avant d’avancer un pion, vérifiez qui peut le prendre.")
    if concept == "pins":
        if WHY.search(text):
            return ("Le clouage compte parce qu’il réduit les réponses de la pièce de devant. Contre un roi, "
                    "un déplacement qui expose l’échec est illégal. Contre une dame, le déplacement reste possible "
                    "si une menace plus forte compense la perte.")
        if EXAMPLE.search(text):
            return ("Imaginez une tour blanche en e1, un cavalier noir en e7 et le roi noir en e8, "
                    "avec la colonne e dégagée entre eux. Le cavalier ne peut pas quitter e7, car il exposerait son roi.")
        return ("Repérez l’attaquant, la pièce devant et la cible derrière. Pour exploiter le clouage, "
                "cherchez un second attaquant ou une case que la pièce clouée ne peut plus défendre par un coup légal. "
                "Vérifiez d’abord si l’adversaire peut capturer l’attaquant, interposer une autre pièce ou déplacer son roi.")
    return None


def apply_topic(board, concept):
    if concept == "pins":
        pinned = [
            f"{chess.square_name(square)} ({color_name(piece.color)})"
            for square, piece in sorted(board.piece_map().items())
            if board.is_pinned(piece.color, square)
        ]
        if not pinned:
            return "Aucun clouage absolu au roi n’apparaît sur l’échiquier affiché. Les clouages relatifs, par exemple devant une dame, demandent une vérification distincte."
        return ("Pièces clouées à leur roi dans cette position · " + ", ".join(pinned) +
                ". Vérifiez les coups sur la ligne du clouage et les captures de l’attaquant avant d’en déduire un gain.")
    if concept == "center_control":
        square_summaries = []
        for square in (chess.D4, chess.E4, chess.D5, chess.E5):
            counts = [len(board.attackers(color, square)) for color in (chess.WHITE, chess.BLACK)]
            square_summaries.append(f"{chess.square_name(square)} ({counts[0]} Blancs, {counts[1]} Noirs)")
        return ("Voici les attaques géométriques sur les quatre cases centrales de l’échiquier affiché · "
                + ", ".join(square_summaries) + ". Comparez les cases disputées et vérifiez les prises légales avant de pousser un pion.")
    return None
