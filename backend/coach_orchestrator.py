import re
import unicodedata

import chess

from rag.retriever import attribution, references

from .chess_analysis import (
    color_name, line_facts, move_facts, move_line, notation, parse_line, question_moves,
)
from .coach_diagnostics import event
from .coach_intent import AnalysisIntent, FOLLOWUP, analysis_intent
from .conversation import board_answer, local_knowledge, scope
from .dialogue import BOARD_FOLLOWUP, apply_topic, local_explanation, previous_topic, topic
from .piece_analysis import COMPARE, piece_evidence, position_activity
from .llm_service import LLMUnavailable, discuss, explain
from .position_evidence import PositionEvidence
from .response_validator import (
    SelectionRejected, validate_discussion, validate_opening_examples, validate_position_answer, validated_line,
)
from .stockfish_service import EngineUnavailable
from .targeted_analysis import candidate_effect, plan, short_line, weakness
from .xai_context import verified_facts

DIRECT = re.compile(
    r"(?:donne|dis|montre|explique|je veux|quelle est|quel est).{0,45}"
    r"(?:reponse|solution|meilleur|variante|sequence)|reponds|directement|sans indice"
    r"|explique.{0,35}pourquoi|pourquoi.{0,40}(?:est-il|est-ce).{0,20}(?:bon|mauvais|meilleur)"
    r"|give me the (?:answer|solution)|answer directly|what is the best"
)


def normalized(question):
    return "".join(c for c in unicodedata.normalize("NFD", question.lower()) if not unicodedata.combining(c))


NO_SOLUTION = re.compile(
    r"(?:sans|ne (?:me )?\w+ pas|pas (?:de|la|le)|no |without|do not|don.t|avoid).{0,60}"
    r"(?:solution|reponse|meilleur coup|variante|answer|best move|line|spoiler)"
)
NUDGE = re.compile(r"\b(?:indices?|hints?|aide.moi a trouver|guide.moi|sans spoiler)\b")
EXPLICIT_SOLUTION = re.compile(
    r"\b(?:donne|dis|montre|revele|je veux|what is|show|tell|give).{0,35}"
    r"(?:solution|reponse|meilleur coup|meilleure (?:sequence|variante)|best (?:move|line)|answer)"
    r"|(?:quelle est|quel est).{0,18}(?:meilleur|solution|reponse)"
)
CONTINUATION = re.compile(
    r"^(?:je (?:ne suis pas|suis pas) (?:d.accord|convaincu)|comment ca|ce coup\b|pourquoi ce coup|"
    r"explique.{0,24}(?:plus simplement|plus profondement|plus clairement|plus court|davantage)|"
    r"pourquoi pas|et l.autre coup|et si je joue ca|and the other move|what if i play that|"
    r"i (?:disagree|don.t agree|am not convinced)|what do you mean|explain (?:more|simpler))"
)
OVERVIEW = re.compile(r"(?:que penses.tu|ton avis|comment (?:est|juges.tu)|what do you think).{0,35}(?:position|echiquier|board)")
PLAN_REQUEST = re.compile(r"\b(?:le plan|un plan|les plans|the plan|plan for)\b")


def guided_mode(text, mode):
    if NO_SOLUTION.search(text):
        return True
    if EXPLICIT_SOLUTION.search(text):
        return False
    if NUDGE.search(text) and not re.search(r"sans indice|without hints", text):
        return True
    return mode == "guided" and not DIRECT.search(text)


def intent(question, mode, previous):
    text = normalized(question)
    tokens = question_moves(question)
    guided = guided_mode(text, mode)
    if len(tokens) > 1 or (tokens and re.search(r"variante|sequence|ligne", text)):
        return "line", guided, tokens
    if tokens:
        return "move", guided, tokens
    if re.search(r"dernier coup|last move|mon coup|coup joue|mon erreur|my mistake|pourquoi .{0,15} mauvais", text):
        return "previous", guided, tokens
    if previous and re.search(r"la reponse|la solution|un autre indice|un indice|pourquoi\s*\?|the answer|the solution|a hint", text):
        return previous, guided, tokens
    if re.search(r"menac|threat|adversaire|que risque|que peut jouer", text):
        return "threat", guided, tokens
    if re.search(r"cette variante|ma variante|sequence proposee", text):
        return "missing_line", guided, tokens
    return "best", guided, tokens


def position_clarification():
    return "Que souhaitez-vous vérifier sur l’échiquier affiché ? Indiquez par exemple un coup, une case ou une menace précise."


async def position_response(board, question, provider, fallback, *, evidence=None, source=None,
                            kind, target=None, guided=False, hint=1, followup="", history=(),
                            hint_focus="", candidates=(), player=None):
    if provider == "local":
        if not guided:
            event("coach.generation", provider_called=None, validation="not_run", reason="local_requested")
        return fallback
    text = normalized(question)
    source = source if source is not None else board
    rows = evidence.rows if evidence is not None and not guided else {}
    recent = board.move_stack[-6:]
    if recent and not guided and evidence is not None:
        start = board.copy()
        for _ in recent:
            start.pop()
        evidence.line(start, recent, "played_history")
    xai_facts = verified_facts(source, question, candidates, evidence) if not guided else None
    if guided:
        # No solution-bearing line, candidate, recent moves, previous answer or
        # annotated RAG example goes into this call.
        context = {"mode": "guided", "fen": board.fen(), "side_to_move": color_name(board.turn),
                   "intent": kind, "niveau_indice": hint, "piste_sans_solution": hint_focus}
        passages = ()
    else:
        context = {
            "mode": "direct", "intent": kind, "fen": source.fen(), "displayed_fen": board.fen(),
            "side_to_move": color_name(source.turn),
            "camp_concerne": color_name(target.side) if target else color_name(board.turn),
            "camp_joueur": color_name(player) if player is not None else None,
            "coups_recents": [row["san"] for row in rows.values() if row["kind"] == "played_history"],
            "coups_demandes": alternatives_or_line(source, candidates, kind),
            "detail": ("simple" if re.search(r"simpl|short|bref", text) else
                       "approfondi" if (target and target.detail) or re.search(r"profond|deeper", text) else "adapté"),
            "question_precedente": followup, "echanges_recents": history,
            "preuves": rows,
            "point_de_depart": [
                f"[[{key}]] {row.get('san') or row.get('text') or row.get('score_statement', '')}"
                for key, row in rows.items() if row["kind"] != "played_history"
            ][:10],
        }
        if xai_facts:
            context["faits_verifies_xai"] = xai_facts
        passages = ([row for row in await references(question, hint=followup) if "fen" not in row][:2]
                    if kind not in ("board", "position", "board_followup") else ())
    repair = None
    for attempt in range(2):
        try:
            data = await explain(provider, question, analysis_context=context, passages=passages, repair=repair)
            answer = validate_position_answer(data, rows, guided=guided, position_fen=source.fen())
        except LLMUnavailable as error:
            event("coach.generation", validation="not_run", fallback_reason=error.reason)
            return {**fallback, "source": "repli local", "fallback_reason": error.reason}
        except SelectionRejected as error:
            event("coach.generation", validation="rejected", rule=error.rule, attempt=attempt + 1,
                  action="retry_once" if not attempt else "explicit_fallback",
                  fallback_reason=None if not attempt else error.rule)
            repair = error
        else:
            event("coach.generation", validation="accepted", attempt=attempt + 1)
            return {"text": answer, "source": provider,
                    **({"references": attribution(passages)} if passages else {})}
    return {**fallback, "source": "repli local", "fallback_reason": repair.rule}


def alternatives_or_line(board, candidates, kind):
    if kind in ("comparison", "alternative"):
        return [move_line(board, [move])[0] for move in candidates]
    return move_line(board, candidates)


async def explain_activity(board, question, text, provider, *, history=(), subject="", guided=False, hint=1):
    facts, clarification = piece_evidence(board, text)
    if clarification:
        return {"text": clarification, "source": "local"}
    comparison = bool(COMPARE.search(text))
    conclusion = (
        "La mobilité seule ne permet pas de classer ces pièces. Comparez les cibles accessibles, "
        "les tâches défensives et les ruptures qui peuvent changer leurs perspectives."
        if comparison else
        "Pour améliorer cette pièce, cherchez une nouvelle ligne ou une case utile. Si un pion ami bloque "
        "une diagonale, vérifiez d’abord ce que sa poussée laisserait en prise."
    )
    passages = await references(question, hint=subject) if provider == "local" and not guided else ()
    evidence = PositionEvidence()
    evidence.observations(facts)
    focus = "Quelles tâches la pièce remplit-elle, et qu’est-ce qui limite sa mobilité ?"
    fallback = {"text": focus if guided else conclusion + "\n\nÉchiquier vérifié\n• " + "\n• ".join(
                facts if comparison else facts[:4]), "source": "local"}
    if passages:
        fallback["references"] = attribution(passages)
    return await position_response(board, question, provider, fallback, evidence=evidence, kind="piece_activity",
                                   guided=guided, hint=hint, history=history, followup=subject, hint_focus=focus)


async def general_answer(question, text, mode, provider, followup, *, history=(), subject=""):
    known_rule = local_knowledge(text) if not followup else None
    if known_rule and provider == "local":
        event("coach.selection", provider_called=None, validation="not_run", reason="known_chess_definition")
        return {"text": known_rule, "source": "local"}
    passages = await references(question, hint=subject)
    concept = topic(normalized(subject or question))
    # Annotated positions are independent examples, so only concept cards can
    # answer a general question when no model response is available.
    passage = next((row for row in passages if "fen" not in row), None)

    def documented_answer(source):
        event("coach.document_answer", source=source, passage_count=1)
        sections = [line.partition(" · ")[2] or line for line in passage["text"].splitlines()]
        explanation = local_explanation(concept, text)
        if not explanation:
            if re.search(r"\b(?:exception|quand|limite|contre.exemple|when)\b", text) and len(sections) > 2:
                explanation = " ".join([sections[2], *sections[4:5]])
            else:
                explanation = " ".join(sections[:2] + sections[4:5])
        return {"text": explanation,
                "source": source, "references": attribution([passage])}

    if provider == "local":
        event("coach.selection", provider_called=None, validation="not_run", reason="local_requested")
        if passage:
            return documented_answer("local")
        explanation = local_explanation(concept, text)
        if explanation:
            return {"text": explanation, "source": "local"}
        return {"text": "Le coach est dédié aux échecs et à leur apprentissage. Pour une question générale "
                        "qui dépasse les règles et notions disponibles en mode local, sélectionnez Ollama ou NVIDIA.",
                "source": "local"}
    context = {"passages": passages} if passages else {}
    if history:
        context["history"] = history
    try:
        data = await discuss(provider, question, followup, guided=guided_mode(text, mode), **context)
        kind, answer = validate_discussion(data)
        if kind == "general":
            validate_opening_examples(answer)
    except LLMUnavailable as error:
        event("coach.selection", validation="not_run", fallback_reason=error.reason)
        fallback_reason = error.reason
    except SelectionRejected as error:
        event("coach.selection", validation="rejected", rule=error.rule, fallback_reason="discussion_rejected")
        fallback_reason = error.rule
    else:
        event("coach.selection", validation="accepted", discussion_kind=kind)
        if answer:
            result = {"text": answer, "source": provider}
            if passages:
                result["references"] = attribution(passages)
            return result
        if kind == "outside":
            return {"text": "Je peux vous aider avec les échecs et leur apprentissage.", "source": "local"}
        if kind == "position":
            return {"text": position_clarification(), "source": "local"}
        return {"text": "Pouvez-vous préciser le point échiquéen que vous voulez comprendre ?", "source": "local"}
    if known_rule:
        return {"text": known_rule, "source": "repli local", "fallback_reason": fallback_reason}
    if passage:
        return {**documented_answer("repli local"), "fallback_reason": fallback_reason}
    explanation = local_explanation(concept, text)
    if explanation:
        return {"text": explanation, "source": "repli local", "fallback_reason": fallback_reason}
    return {"text": "Le fournisseur n’a pas fourni de réponse générale utilisable. "
                    "Vous pouvez réessayer ou choisir un autre fournisseur.",
            "source": "repli local", "fallback_reason": fallback_reason}


def score_label(score):
    if score["cp"] is not None:
        return f"{score['cp'] / 100:+.2f}".replace(".", ",")
    if score["mate"] == 0:
        return f"mat sur l’échiquier, victoire des {score['winner']}"
    return f"mat en {abs(score['mate'])} pour les {score['winner']}"


def summary(analysis):
    label = score_label(analysis["score"])
    if analysis["depth"] is None:
        return f"Résultat de la position finale · {label}."
    return f"Évaluation · {label} (point de vue des Blancs, profondeur {analysis['depth']})."


def score_comparison(board, played, best):
    if played["depth"] != best["depth"]:
        return "Les deux recherches ont atteint des profondeurs différentes. L’écart de score est indicatif."
    ours, reference = played["score"]["cp"], best["score"]["cp"]
    if ours is None or reference is None:
        return ""
    gap = (reference - ours) * (1 if board.turn else -1)
    if gap >= 30:
        amount = f"{gap / 100:.2f}".replace(".", ",")
        return (f"Écart calculé pour les {color_name(board.turn)} · "
                f"{amount} pion(s) en faveur de la continuation de référence.")
    if gap <= -30:
        return "Les recherches divergent sur le classement des deux coups. Il faudrait approfondir la comparaison."
    return "Les scores des deux recherches restent proches ou leur ordre varie avec le budget."


def guided_prompt(board, analysis, level):
    if not analysis or not analysis["line"]:
        return "Quels échecs, prises et menaces pouvez-vous vérifier dans cette position ?"
    moves = validated_line(board, analysis)
    move = moves[0]
    if level >= 3:
        if len(moves) > 1:
            after = board.copy()
            after.push(move)
            reply = moves[1]
            if after.gives_check(reply):
                return "Après le coup que vous envisagez, cherchez un échec adverse avant de poursuivre le calcul."
            if after.is_capture(reply):
                return "Après le coup que vous envisagez, vérifiez les prises adverses et les reprises possibles."
        return "Vérifiez le trait suivant. Quelle pièce adverse peut améliorer sa position et quelles cases lui restent accessibles ?"
    if level >= 2:
        return "Comparez deux coups candidats. Lequel laisse à l’adversaire la réponse la moins gênante ?"
    if board.gives_check(move):
        return "Commencez par les échecs légaux. Lequel laisse le moins de réponses au roi adverse ?"
    if board.is_capture(move):
        return "Examinez les prises légales et calculez la meilleure réponse adverse après chacune."
    return "Comparez les coups calmes. Après chacun, quelle serait la réponse adverse la plus gênante ?"


def normalize_san(question):
    return re.sub(r"(?<!\w)[CFTD](?=[a-h1-8x]*[a-h][1-8](?!\w))",
                  lambda match: match[0].translate(str.maketrans("CFTD", "NBRQ")), question)


def historical_intent(text):
    if re.search(r"qu.aurais.je du jouer|what should i have played", text):
        return "previous_best"
    if re.search(r"pourquoi.{0,45}(?:ce coup|cette erreur)|why.{0,30}this move", text):
        return "previous"
    if re.search(r"quelle etait la menace|what was the threat", text):
        return "threat"
    if re.search(r"quel etait.{0,30}plan|what was my.{0,20}plan", text):
        return "plan"
    if re.search(r"si j.avais joue|what if i had played", text):
        return "consequence"
    return None


async def coach(board, question, mode, provider, engine, *, hint=1, followup="", history=(),
                historical=False, player=None, agent=None):
    text = normalized(question)
    exact_kind = historical_intent(text) if historical else None
    routing_question = normalize_san(question)
    subject = previous_topic(text, history, followup, normalized)
    if CONTINUATION.search(text) and history:
        subject = next((turn["question"] for turn in reversed(history)
                        if not CONTINUATION.search(normalized(turn["question"]))
                        or question_moves(normalize_san(turn["question"]))
                        or (board.move_stack and re.search(r"^(?:pourquoi ce coup|why this move)",
                                                          normalized(turn["question"])))), subject or followup)
    if subject:
        followup = subject
    question_scope = scope(routing_question, text)
    if exact_kind and question_scope != "external_position":
        question_scope = "engine"
    followup_routing = normalize_san(followup)
    followup_text = normalized(followup)
    followup_scope = scope(followup_routing, followup_text) if followup else None
    if followup and (PLAN_REQUEST.search(followup_text) or OVERVIEW.search(followup_text)
                     or (board.move_stack and re.search(r"^(?:pourquoi ce coup|why this move)", followup_text))):
        followup_scope = "engine"
    if followup_scope == "engine" and re.fullmatch(
            r"(?:et l.autre coup|et si je joue ca|and the other move|what if i play that)[ ?.!,]*", text):
        question_scope = "engine"
    async def run_agent(kind, source, candidates=(), side=None):
        async def fallback(limited_engine):
            return await coach(board, question, mode, "local", limited_engine, hint=hint, followup=followup,
                               history=history, historical=historical, player=player)

        result = await agent.run(board=board, source=source, question=question, provider=provider,
                                 engine=engine, kind=kind, candidates=candidates, normalize=normalize_san,
                                 history=history, followup=followup, side=side, fallback=fallback)
        if subject:
            result["subject"] = subject
        return result
    inherited = bool(followup_scope in ("engine", "position") and CONTINUATION.search(text)
                     and not question_moves(routing_question))
    if (OVERVIEW.search(text) or PLAN_REQUEST.search(text) or inherited
            or (guided_mode(text, mode) and (NO_SOLUTION.search(text) or NUDGE.search(text))
                and (followup_scope in ("engine", "position") or not followup))
            or re.search(r"^(?:quelle est la menace|what is the threat)", text)
            or (board.move_stack and re.search(r"^(?:pourquoi ce coup|why this move)", text))):
        if question_scope not in ("external_position", "board") and (question_scope != "general" or not re.search(
                r"\b(?:les grands maitres|en general|ouverture|sicilien\w*|sicilian|dans les (?:finales|ouvertures)|du gambit|de la defense)\b", text)):
            question_scope = "engine"
    activity = normalized(subject) if subject and not question_moves(routing_question) else text
    if question_scope != "external_position" and position_activity(activity):
        event("coach.scope", scope="piece_activity")
        if agent is not None and provider != "local" and not guided_mode(text, mode):
            return await run_agent("piece_activity", board)
        result = await explain_activity(board, question, activity, provider, history=history, subject=subject,
                                        guided=guided_mode(text, mode), hint=hint)
        if subject:
            result["subject"] = subject
        return result
    if BOARD_FOLLOWUP.search(text) and subject and not (agent is not None and guided_mode(text, mode)):
        evidence = apply_topic(board, topic(normalized(subject)))
        if evidence:
            event("coach.scope", scope="board_followup")
            if provider == "local":
                return {"text": evidence, "source": "local"}
            facts = PositionEvidence()
            facts.observations([evidence])
            return await position_response(board, question, provider, {"text": evidence, "source": "local"},
                                           evidence=facts, kind="board_followup", history=history, followup=subject)
    if followup_scope == "engine" and FOLLOWUP.fullmatch(text):
        question_scope = "engine"
    if question_scope == "engine" and followup_scope == "general" and re.fullmatch(
            r"(?:donne.moi|montre.moi|give me) (?:un (?:autre )?indice|la (?:solution|reponse)|a hint|the (?:answer|solution))[ ?!.]*",
            text):
        question_scope = "general"
    if agent is not None and guided_mode(text, mode) and question_scope in ("board", "position"):
        focus = "Quel détail de la position vous aiderait à vérifier votre idée ?"
        return await position_response(board, question, provider, {"text": focus, "source": "local"},
                                       kind=question_scope, guided=True, hint=hint, hint_focus=focus)
    event("coach.scope", scope=question_scope)
    if not question_moves(routing_question) and re.search(
            r"^(?:pourquoi pas (?:cet autre|ce) coup|why not (?:that|the other) move)", text):
        return {"text": "Quel autre coup voulez-vous comparer ? Donnez sa notation et je vérifierai l’idée.",
                "source": "local"}
    if question_scope == "general":
        # A short follow-up can refer to several turns, while independent
        # questions still retain their own retrieval terms.
        result = await general_answer(question, text, mode, provider, followup if followup_scope == "general" else "",
                                      history=history, subject=subject)
        if subject:
            result["subject"] = subject
        return result
    if question_scope == "external_position":
        event("coach.selection", provider_called=None, validation="not_run", reason="external_position")
        return {"text": "Chargez le FEN dans l’échiquier, puis posez de nouveau votre question sur cette position.",
                "source": "local"}
    if question_scope == "position" and re.search(r"pourquoi ce coup|why this move", text):
        return {"text": "De quel coup parlez-vous ? Donnez sa notation ou jouez-le sur l’échiquier.",
                "source": "local"}
    if question_scope in ("board", "position"):
        event("coach.selection", provider_called=None, validation="not_run", reason=question_scope)
        answer = board_answer(board, question, text) if question_scope == "board" else position_clarification()
        if provider == "local":
            return {"text": answer, "source": "local"}
        evidence = PositionEvidence()
        evidence.add("observation", text=answer, fen=board.fen())
        return await position_response(board, question, provider, {"text": answer, "source": "local"},
                                       evidence=evidence, kind=question_scope, history=history, followup=followup)
    previous_kind, previous_tokens = None, []
    if followup_scope == "engine":
        previous_kind, _, previous_tokens = intent(followup_routing, "direct", None)
        if PLAN_REQUEST.search(followup_text):
            previous_kind = "plan"
        elif OVERVIEW.search(followup_text):
            previous_kind = "overview"
        elif board.move_stack and re.search(r"^(?:pourquoi ce coup|why this move)", followup_text):
            previous_kind = "previous"
    kind, guided, tokens = intent(routing_question, mode, previous_kind)
    target = analysis_intent(text, board.turn, kind)
    if exact_kind:
        side = player if exact_kind == "plan" and not target.explicit_side and player is not None else target.side
        target = AnalysisIntent(exact_kind, side, target.detail, target.explicit_side)
    if followup_scope == "engine" and FOLLOWUP.fullmatch(text):
        prior = analysis_intent(normalized(followup), board.turn, previous_kind)
        target = analysis_intent(text, target.side if target.explicit_side else prior.side, prior.kind)
        tokens = previous_tokens
    kind = target.kind
    if not exact_kind:
        if inherited and previous_kind:
            prior = analysis_intent(followup_text, board.turn, previous_kind)
            kind, tokens = prior.kind, previous_tokens
            if prior.explicit_side and not target.explicit_side:
                target = AnalysisIntent(kind, prior.side, target.detail, True)
            if len(tokens) == 1 and re.search(r"et si je joue ca|what if i play that", text):
                kind = "consequence"
        elif PLAN_REQUEST.search(text) and not re.search(r"planche|contre le mat", text):
            kind = "plan"
        elif OVERVIEW.search(text):
            kind = "overview"
        elif board.move_stack and not tokens and re.search(r"^(?:pourquoi ce coup|why this move)", text):
            kind = "previous"
        elif tokens and re.search(r"pourquoi pas|why not|pas d.accord|not convinced|disagree", text):
            # A named objection is checked against the unrestricted reference.
            kind = "move" if len(tokens) == 1 else "comparison"
    if not target.explicit_side and player is not None and kind in ("plan", "weakness", "overview"):
        target = AnalysisIntent(kind, player, target.detail, False)
    event("coach.route", intent=kind, guided=guided, side=color_name(target.side), detailed=target.detail)

    def skipped(reason, text, source="local"):
        event("coach.selection", provider_called=None, validation="not_run", reason=reason)
        return {"text": text, "source": source}

    if not tokens and followup and kind == previous_kind:
        tokens = previous_tokens
    source = board
    candidates = []
    if kind in ("previous", "previous_best"):
        if not board.move_stack:
            return skipped("no_previous_move", "Aucun dernier coup dans l’historique affiché. Indiquez un coup à analyser.")
        source = board.copy()
        last = source.pop()
        if kind == "previous":
            candidates = [last]
        else:
            kind = "best"
    elif kind in ("move", "line", "comparison", "consequence", "alternative") and tokens:
        try:
            if target.explicit_side and target.side != board.turn:
                return skipped("candidate_wrong_turn", f"Les {color_name(board.turn)} ont le trait. Indiquez d’abord leur coup pour examiner la réponse adverse.")
            candidates = ([parse_line(source, [token])[0] for token in dict.fromkeys(tokens)]
                          if kind in ("comparison", "alternative") else parse_line(source, tokens))
        except ValueError as error:
            return skipped("invalid_candidate", str(error))
    elif kind == "missing_line":
        return skipped("missing_line", "Indiquez les coups de la variante en SAN ou en UCI pour que je puisse les vérifier.")
    elif kind == "consequence":
        return skipped("missing_candidate", "Indiquez le coup envisagé pour l’analyser dans la position consultée.")

    if source.is_game_over():
        outcome = source.outcome()
        if outcome.winner is not None:
            text = f"Échec et mat sur l’échiquier. Les {color_name(outcome.winner)} gagnent."
        else:
            text = "La position affichée termine la partie par une nulle."
        return skipped("terminal_position", text)

    if provider != "local" and not guided and kind == "move" and len(candidates) == 1:
        from .direct_coach import explicit_move, answer as direct_answer
        selected = explicit_move(source, question, mode)
        if selected == candidates[0]:
            return await direct_answer(source, selected, question, provider, engine, history=history, player=player)

    if agent is not None and provider != "local" and not guided:
        return await run_agent(kind, source, candidates, color_name(target.side))

    evidence = PositionEvidence()

    async def analyse(snapshot, roots=None, **kwargs):
        result = await engine.analyse(snapshot, roots, **kwargs) if roots is not None else await engine.analyse(snapshot, **kwargs)
        if not guided:
            evidence.engine(snapshot, result, roots, summary(result))
        return result

    async def give_hint(focus, safe_focus="Comparez les réponses possibles avant de choisir."):
        return await position_response(board, question, provider, skipped("guided", focus), kind=kind,
                                       guided=True, hint=hint, hint_focus=safe_focus)

    required = []
    if exact_kind == "previous_best":
        required.append(f"Je reviens à la position avant {source.san(last)}, où les {color_name(source.turn)} avaient le trait.")
    facts = []
    comparison = ""
    reference = None
    parallel = kind in ("comparison", "alternative")
    anchor = (" / ".join(source.san(move) for move in candidates) if parallel
              else notation(move_line(source, candidates)))
    if candidates:
        required.append(f"{'Coup joué' if kind == 'previous' else 'À examiner'} · {anchor}.")
    try:
        if kind in ("weakness", "plan", "overview"):
            if guided:
                return await give_hint("Quelles pièces ont le moins de cases utiles ? Cherchez d’abord une façon de les améliorer.")
            if kind == "overview":
                own = plan(source, target.side)
                weak = weakness(source, target.side)
                other = weakness(source, not target.side)
                observations = [own[0], weak[0], other[0], *own[1:], *weak[1:], *other[1:]]
                evaluation = await analyse(source)
                observations.append(summary(evaluation))
            else:
                observations = weakness(source, target.side) if kind == "weakness" else plan(source, target.side)
            required.append(observations[0])
            facts = observations[1:]
            if kind == "plan" and source.turn != target.side:
                required.append(f"Les {color_name(source.turn)} ont le trait. Le plan dépend de leur prochain coup.")
        elif kind == "consequence":
            after = source.copy()
            after.push(candidates[0])
            reply = await analyse(after)
            replies = validated_line(after, reply)
            if guided:
                return await give_hint(guided_prompt(after, reply, hint), guided_prompt(after, reply, 1))
            if replies:
                required[:] = [f"Après {anchor}, Stockfish envisage d’abord {after.san(replies[0])} pour les {color_name(after.turn)}."]
                effects = candidate_effect(after, reply)
                required.extend(effects or ["Le premier coup de réponse n’établit pas de conséquence tactique immédiate."])
                if len(replies) > 1:
                    required.append(f"Exemple de réponse et de suite · {short_line(reply, target.detail, count=2)}.")
                facts = candidate_effect(after, reply, reply_only=True)
            else:
                required.append("Ce coup termine la partie.")
            required.append(summary(reply))
        elif kind in ("comparison", "alternative"):
            if target.explicit_side and target.side != source.turn:
                return skipped("candidate_wrong_turn", f"Les {color_name(source.turn)} ont le trait. Indiquez leur coup pour examiner les alternatives adverses.")
            if guided:
                return await give_hint("Comparez les réponses adverses les plus contraignantes après chaque coup candidat.")
            if len(candidates) != 2 and kind == "comparison":
                return skipped("too_many_candidates", "Indiquez deux coups à comparer pour cette recherche.")
            if kind == "alternative" and candidates:
                remaining = [move for move in source.legal_moves if move not in candidates]
                if not remaining:
                    return skipped("no_alternative", "Aucun autre coup légal dans cette position.")
                analyses = [await analyse(source, remaining)]
            elif kind == "alternative":
                reference = await analyse(source)
                best = validated_line(source, reference)[0]
                remaining = [move for move in source.legal_moves if move != best]
                if not remaining:
                    return skipped("no_alternative", "Aucun autre coup légal dans cette position.")
                alternative = await analyse(source, remaining, depth=reference["depth"])
                analyses = [reference, alternative]
            else:
                analyses = [await analyse(source, [move]) for move in candidates]
            required[:] = ["Comparaison des coups candidats." if kind == "comparison" else "Alternative calculée dans cette position."]
            for analysis in analyses:
                move = validated_line(source, analysis)[0]
                required.append(f"{source.san(move)} · {score_label(analysis['score'])} pour le point de vue des Blancs "
                                f"(profondeur {analysis['depth']}).")
                facts.extend(candidate_effect(source, analysis, reply_only=True))
            if len(analyses) == 2:
                first, second = analyses
                white_first, white_second = first["score"]["cp"], second["score"]["cp"]
                if white_first is not None and white_second is not None and first["depth"] == second["depth"]:
                    gap = (white_first - white_second) * (1 if source.turn else -1)
                    if abs(gap) >= 30:
                        preferred = first if gap > 0 else second
                        required.insert(1, f"À cette profondeur, le calcul favorise {preferred['line'][0]['san']} pour les {color_name(source.turn)}.")
                comparison = "Les scores sont des estimations de recherches distinctes."
        elif kind == "line" and not guided:
            after = source.copy()
            for move in candidates:
                after.push(move)
            reply = await analyse(after)
            replies = validated_line(after, reply)
            if replies:
                required.append(f"Après la variante proposée, la réponse calculée commence par {short_line(reply, target.detail, count=2)}.")
                facts = candidate_effect(after, reply)
            else:
                required.append("La variante proposée termine la partie.")
            required.append(summary(reply))
        elif kind == "threat":
            attacking_side = target.side if target.explicit_side else not source.turn
            simulate_pass = attacking_side != source.turn
            if simulate_pass and source.is_check():
                if guided:
                    return await give_hint("Votre roi est en échec. Quels coups légaux peuvent le mettre à l’abri ?")
                replies = [source.san(move) for move in source.legal_moves]
                return skipped("check_legal_replies", "Votre roi est en échec. Réponses légales · " + ", ".join(replies) + ".")
            hypothetical = source
            if simulate_pass:
                hypothetical = source.copy(stack=False)
                hypothetical.push(chess.Move.null())
                hypothetical.clear_stack()
            reference = await analyse(hypothetical)
            line = short_line(reference, target.detail, count=2)
            facts = candidate_effect(hypothetical, reference)
            if not line:
                return skipped("empty_threat_line", "Dans la simulation où le trait passe à l’adversaire, aucune continuation n’est disponible.")
            if guided:
                text = guided_prompt(hypothetical, reference, hint)
                if simulate_pass:
                    text = "Imaginez que l’adversaire a le trait. " + text
                return await give_hint(text, guided_prompt(hypothetical, reference, 1))
            if simulate_pass:
                required.append("Test de menace · on donne fictivement le trait à l’adversaire. Les possibilités changent après votre vrai coup.")
            required.extend([f"Ressource calculée pour les {color_name(attacking_side)} · {line}.", summary(reference)])
        else:
            reference = await analyse(source)
            best_moves = validated_line(source, reference)
            best_line = short_line(reference, target.detail, count=6)
            best_facts = line_facts(source, best_moves)
            if guided:
                if candidates:
                    after = source.copy()
                    for move in candidates:
                        after.push(move)
                    reply = await analyse(after)
                    prompt = ("Qu’est-ce qui met fin à la partie dans cette variante ?" if after.is_game_over()
                              else "Calculez maintenant la réponse. " + guided_prompt(after, reply, hint))
                else:
                    prompt = guided_prompt(source, reference, hint)
                return await give_hint(prompt, guided_prompt(source, reference, 1))
            if candidates:
                facts = line_facts(source, candidates)
                if candidates[0].uci() == reference["line"][0]["uci"]:
                    required.insert(0 if kind == "move" else len(required),
                                    f"{source.san(candidates[0])} est le premier choix de Stockfish à cette profondeur.")
                    if source.legal_moves.count() == 1:
                        required.append(f"{source.san(candidates[0])} est aussi le seul coup légal dans cette position.")
                    played = reference
                else:
                    required.insert(0 if kind == "move" else len(required),
                                    f"Stockfish place {reference['line'][0]['san']} en tête à cette profondeur.")
                    played = (await analyse(source, [candidates[0]], depth=reference["depth"])
                              if kind != "line" else None)
                played_line = short_line(played, target.detail, count=2)
                effects = candidate_effect(source, played, reply_only=True)
                if played is not reference:
                    required.append(f"En imposant {source.san(candidates[0])} · {played_line}.")
                facts = list(dict.fromkeys(effects + move_facts(source, candidates[0])))
                comparison = score_comparison(source, played, reference) if played and played is not reference else ""
            else:
                facts = best_facts
            if kind == "best" and not re.search(
                    r"evalue|evaluate|evaluation|avantage|qui gagne|who (?:is winning|has the advantage)", text):
                required.append(f"Continuation de référence au budget choisi · {best_line}.")
            elif kind == "best":
                facts = []
            if kind == "best":
                required.append(summary(reference))
    except (EngineUnavailable, ValueError) as error:
        if not guided and not parallel:
            required.extend(line_facts(source, candidates))
        required.append(str(error))
        if guided:
            required.append("Vérifiez les échecs et les prises disponibles dans la position concernée.")
        reason = "engine_unavailable" if isinstance(error, EngineUnavailable) else "engine_line_invalid"
        return skipped(reason, "\n\n".join(required), "moteur indisponible")

    if comparison:
        required.append(comparison)
    if not facts and kind in ("move", "previous", "line"):
        required.append("Les faits extraits de cette ligne ne suffisent pas à expliquer le choix.")
    elif kind in ("move", "previous"):
        required.append("La réponse calculée illustre une conséquence possible du coup.")
    if kind == "threat":
        required.append("Principe général · une pièce attaquée peut encore être défendue, déplacée ou échangée.")

    # Anchor the requested move even when the model prefers later events in the line.
    anchors = move_facts(source, candidates[0]) if candidates else []
    required.extend(anchors)
    facts = [fact for fact in dict.fromkeys(facts) if fact not in anchors]
    if candidates:
        if parallel:
            for move in candidates:
                evidence.line(source, [move], "candidate")
        else:
            evidence.line(source, candidates, "candidate")
    # Human-readable observations supplement structured searches. Do not send
    # the fallback's narrative, conclusions or mandatory summary to the LLM.
    observations = facts + anchors
    if kind in ("plan", "weakness", "overview"):
        observations = [fact for fact in [*observations, *required[:1]]
                        if not fact.startswith("Évaluation ·")]
    if kind == "threat" and simulate_pass:
        for row in evidence.rows.values():
            if row["kind"] == "engine":
                row["hypothesis"] = "Passage fictif du trait; les réponses changent après un vrai coup."
        observations += ["Simulation: passage fictif du trait, pas une position de la partie."]
    evidence.observations(observations)
    fallback_text = "\n\n".join(required)
    if facts:
        fallback_text += "\n\nFaits vérifiés\n• " + "\n• ".join(facts[:4])
    fallback = {"text": fallback_text, "source": "local"}
    return await position_response(board, question, provider, fallback, evidence=evidence, source=source,
                                   kind=kind, target=target, followup=followup, history=history,
                                   candidates=candidates, player=player)
