"""Bounded planning for positional turns. The model supplies decisions, never code."""
import asyncio
import json
import math
import os
import re
from time import perf_counter
from urllib.parse import quote

import chess
import httpx

from rag.retriever import attribution

from .chess_analysis import color_name, move_line
from .coach_diagnostics import event
from .coach_tools import TOOLS, CoachTools, ToolError, native_tools
from .llm_service import DEFAULT_OPENROUTER_MODEL, COACH_SYSTEM, CONTEXT_SECURITY, LLMUnavailable, complete, conversation_context
from .response_validator import SelectionRejected, validate_position_answer



def budget(name, default, lower, upper, convert=int):
    try:
        value = convert(os.getenv(name, str(default)))
        if math.isfinite(value) and lower <= value <= upper:
            return value
    except ValueError:
        pass
    return default


class Capabilities:
    """Cache only explicit tool support from the configured endpoint's metadata."""

    def __init__(self):
        self.cache = {}
        self.lock = asyncio.Lock()

    async def native(self, provider):
        if provider == "gemini":
            return False
        if provider == "ollama":
            model = os.getenv("OLLAMA_MODEL", "qwen2.5:3b").strip()
            endpoint = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").strip().rstrip("/")
        else:
            model = os.getenv("OPENROUTER_MODEL", DEFAULT_OPENROUTER_MODEL).strip()
            endpoint = "https://openrouter.ai/api/v1/models/"
            if not os.getenv("OPENROUTER_API_KEY", "").strip():
                return False
        key = (provider, endpoint, model)
        async with self.lock:
            cached = self.cache.get(key)
            if cached and cached[0] > perf_counter():
                return cached[1]
            supports = False
            try:
                async with asyncio.timeout(1.5), httpx.AsyncClient(timeout=1.5, trust_env=provider != "ollama") as client:
                    if provider == "ollama":
                        response = await client.post(endpoint + "/api/show", json={"model": model})
                        response.raise_for_status()
                        supports = "tools" in response.json().get("capabilities", [])
                    elif re.fullmatch(r"[\w.-]+/[\w.:-]+", model):
                        response = await client.get(endpoint + quote(model, safe="/:") + "/endpoints")
                        response.raise_for_status()
                        supports = any("tools" in row.get("supported_parameters", [])
                                       for row in response.json()["data"]["endpoints"])
            except (httpx.HTTPError, httpx.InvalidURL, ValueError, AttributeError, KeyError, TypeError, TimeoutError):
                pass
            if len(self.cache) >= 16:
                self.cache.clear()
            self.cache[key] = (perf_counter() + (600 if supports else 60), supports)
            event("coach.agent_capability", provider=provider, native=supports)
            return supports


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def decode(provider, response, native):
    """Normalize either wire format to the same validated action."""
    if native:
        calls = response.get("tool_calls") if isinstance(response, dict) else None
        if calls:
            try:
                if (not isinstance(calls, list) or len(calls) != 1
                        or calls[0].get("type", "function" if provider == "ollama" else None) != "function"):
                    raise ValueError
                call = calls[0]
                function = call["function"]
                arguments = function["arguments"]
                if isinstance(arguments, str) and len(arguments) <= 1200:
                    arguments = json.loads(arguments)
                if provider == "openrouter" and not re.fullmatch(r"[\w-]{1,160}", call["id"]):
                    raise ValueError
                clean = {"type": "function", "function": {"name": function["name"], "arguments":
                         compact(arguments) if provider == "openrouter" else arguments}}
                if provider == "openrouter":
                    clean["id"] = call["id"]
                return {"tool": function["name"], "arguments": arguments}, clean
            except (ValueError, KeyError, IndexError, TypeError, AttributeError):
                raise ToolError("invalid_native_call") from None
        content = response.get("content") if isinstance(response, dict) else None
        if isinstance(content, str) and content.strip():
            try:
                legacy = json.loads(content)
            except ValueError:
                legacy = None
            answer = legacy["answer"] if isinstance(legacy, dict) and "answer" in legacy else content
            return {"tool": "final", "answer": answer}, None
        raise ToolError("invalid_native_final")
    if isinstance(response, str) and response.strip():
        return {"tool": "final", "answer": response}, None
    if isinstance(response, dict) and "tool" not in response and "answer" in response:
        return {"tool": "final", "answer": response["answer"]}, None
    if not isinstance(response, dict) or not isinstance(response.get("tool"), str):
        raise ToolError("invalid_agent_decision")
    return response, None


def native_feedback(provider, call, name, result):
    assistant = {"role": "assistant", "content": "", "tool_calls": [call]}
    tool = {"role": "tool", "content": compact(result)}
    if provider == "ollama":
        tool["tool_name"] = name
    else:
        tool["tool_call_id"] = call["id"]
    return [assistant, tool]


class CoachAgent:
    def __init__(self):
        self.capabilities = Capabilities()

    async def run(self, *, board, source, question, provider, engine, kind, candidates, normalize,
                  history, followup, side, fallback, conversation=None):
        started = perf_counter()
        seconds = budget("COACH_AGENT_SECONDS", 35.0, 2, 90, float)
        calls_limit = budget("COACH_AGENT_TOOLS", 4, 1, 6)
        tools = CoachTools(board, engine, normalize=normalize,
                           searches=budget("COACH_AGENT_SEARCHES", 4, 1, 6))
        if conversation is not None and not conversation.guided:
            # Replayed game moves are legal evidence, distinct from a forecast.
            recent = board.move_stack[-12:]
            replay = board.copy()
            for _ in recent:
                replay.pop()
            for offset in range(0, len(recent), 6):
                group = recent[offset:offset + 6]
                tools.evidence.line(replay, group, "played_history")
                for move in group:
                    replay.push(move)
        calls = 0
        reason = "agent_generation_budget"
        allowed = conversation.allowed_tools if conversation is not None else None
        registered = {name: entry for name, entry in TOOLS.items() if allowed is None or name in allowed}
        try:
            # Reserve time for the deterministic path if the planning loop stalls.
            async with asyncio.timeout(seconds - min(3, seconds / 3)):
                use_native = await self.capabilities.native(provider)
                base = {"question": question, "fen": board.fen(), "trait": color_name(board.turn),
                        "fen_reference": source.fen(), "camp_concerne": side,
                        "coups_recents": move_line(board.root(), board.move_stack)[-4:],
                        "coups_cites": [source.san(move) if move in source.legal_moves else move.uci()
                                       for move in candidates], "intention_suggeree": kind,
                        "question_precedente": followup,
                        "echanges": conversation_context(history)}
                if conversation is not None:
                    base.pop("echanges", None)
                    base.update(conversation.context)
                observations, native_history = [], []
                repair = False
                for step in range(calls_limit + 3):
                    available = calls < calls_limit
                    contract = (
                        CONTEXT_SECURITY + " Les appels d’outils sont limités à un par décision. "
                        "reference=current ou before_last, after est une suite légale en SAN/UCI, JAMAIS un FEN. "
                        "Le FEN serveur est déjà fourni : pour l'analyser, arguments={reference:current,after:[],count:1}. "
                        "Les preuves hypothétiques correspondent à un passage fictif du trait. "
                    )
                    if not available:
                        contract += "Le budget d’outils est épuisé. "
                    if not use_native:
                        contract += (
                            'Pour demander un outil, utilise {"tool":"nom","arguments":{…}}. '
                            "Pour répondre à l’utilisateur, écris ton texte librement."
                        )
                    context = {**base, "preuves": tools.evidence.rows}
                    if conversation is not None:
                        context.pop("preuves", None)
                        context.update(
                            faits_python={key: row for key, row in tools.evidence.rows.items()
                                          if row.get("kind") != "engine" and not row.get("hypothesis")},
                            analyses_stockfish={key: row for key, row in tools.evidence.rows.items()
                                                if row.get("kind") == "engine" and not row.get("hypothesis")},
                            hypotheses={key: row for key, row in tools.evidence.rows.items() if row.get("hypothesis")},
                            documents_rag=[{"id": row["id"], "text": row["text"][:1600]}
                                           for row in tools.documents],
                        )
                        if conversation.guided:
                            contract += " L’utilisateur refuse la solution : donne seulement un indice sans coup, case ou variante."
                    if not use_native:
                        context["outils"] = {name: {"description": desc, "arguments_schema": model.model_json_schema()}
                                             for name, (model, desc) in registered.items()} if available else {}
                        context["observations"] = observations
                    messages = [{"role": "system", "content": conversation.system if conversation is not None else COACH_SYSTEM},
                                {"role": "system", "content": contract},
                                {"role": "user", "content": compact(context)}, *native_history]
                    if len(compact(messages)) > 28000:
                        reason = "agent_context_budget"
                        break
                    try:
                        declared = [tool for tool in native_tools() if tool["function"]["name"] in registered]
                        response = await complete(provider, messages, None, task="agent",
                                                  tools=(declared if available else []) if use_native else None)
                    except LLMUnavailable as error:
                        if use_native and error.reason in ("http_400", "http_404", "http_422"):
                            use_native = False
                            native_history.clear()
                            event("coach.agent_protocol", protocol="json", reason=error.reason)
                            continue
                        if error.reason.startswith("model_content"):
                            reason = error.reason
                            break
                        return {"source": "repli local", "fallback_reason": error.reason}
                    try:
                        action, native_call = decode(provider, response, use_native)
                        name = action["tool"]
                        if name == "final":
                            if "answer" not in action:
                                raise ToolError("invalid_final_shape")
                            text = action["answer"]
                            if (isinstance(text, str) and tools.completed and re.search(
                                    r"probl[eè]me.{0,60}(?:arguments|acc[eé]der|informations)|"
                                    r"(?:cannot|unable to).{0,30}(?:access|arguments)|fournir.{0,20}FEN", text, re.I)):
                                error = SelectionRejected("agent_false_access_error")
                                error.fragment = "La position vérifiée et les résultats des outils sont disponibles. Réponds à partir de ces résultats ; ne prétends pas qu'ils sont inaccessibles."
                                raise error
                            if isinstance(text, str):
                                cited = re.findall(r"\[\[(e\d+)\]\]", text)
                                if any(tools.evidence.rows.get(key, {}).get("hypothesis") for key in cited) and not re.search(
                                        r"hypoth|ficti|had the move|avaient le trait|simul", text, re.I):
                                    raise SelectionRejected("agent_hypothetical_scope")
                            answer = (conversation.validate(text, tools.evidence.rows) if conversation is not None else
                                      validate_position_answer({"answer": text}, tools.evidence.rows,
                                                               guided=False, position_fen=source.fen()))
                            event("coach.agent_validation", accepted=True, protocol="native" if use_native else "json")
                            return {"source": provider, "text": answer,
                                    **({"references": attribution(tools.documents)} if tools.documents else {})}
                        if not available:
                            reason = "agent_tool_budget"
                            break
                        calls += 1
                        if set(action) != {"tool", "arguments"} or not isinstance(action["arguments"], dict):
                            raise ToolError("invalid_tool_arguments")
                        try:
                            if name not in registered:
                                raise ToolError("tool_not_available" if name in TOOLS else "unknown_tool")
                            result = await tools.call(name, action["arguments"])
                        except ToolError as error:
                            event("coach.agent_tool_error", tool=name if name in TOOLS else "invalid", reason=str(error))
                            result = {"error": str(error), "position_fen": board.fen(),
                                      "expected_arguments_schema": registered[name][0].model_json_schema() if name in registered else None,
                                      "recovery": "Le FEN est déjà connu. Pour le contexte courant, appelle get_position_context avec reference=current et after=[]. Ne supprime pas une variante illégale pour la présenter comme vérifiée."}
                        observations.append({"outil": name if name in TOOLS else "inconnu", "resultat": result})
                        if native_call:
                            native_history.extend(native_feedback(provider, native_call, name, result))
                    except SelectionRejected as error:
                        reason = error.rule
                        event("coach.agent_validation", accepted=False, reason=reason)
                        if repair:
                            return {"source": "repli local", "fallback_reason": reason}
                        repair = True
                        base["correction"] = {"regle": error.rule, "fragment": error.fragment}
                        if hasattr(error, "details"):
                            base["correction"]["faits_correctifs"] = error.details
                    except ToolError as error:
                        reason = str(error)
                        if use_native:
                            use_native = False
                            native_history.clear()
                            event("coach.agent_protocol", protocol="json", reason=reason)
                            continue
                        break
        except TimeoutError:
            reason = "agent_deadline"
        finally:
            event("coach.agent_loop", duration_ms=round((perf_counter() - started) * 1000),
                  tools=calls, searches=len(tools.searches))
        event("coach.agent_fallback", reason=reason)
        if reason == "agent_deadline":
            return {"source": "repli local", "fallback_reason": "agent_deadline"}
        remaining = seconds - (perf_counter() - started)
        if remaining > 0:
            try:
                async with asyncio.timeout(remaining):
                    result = await fallback(tools)
                    return {**result, "agent_fallback": reason}
            except TimeoutError:
                pass
        return {"source": "repli local", "fallback_reason": "AgentTimeout"}
