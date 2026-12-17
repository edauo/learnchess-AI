from contextvars import ContextVar


model_used = ContextVar("coach_model_used", default=None)
provider_called = ContextVar("coach_provider_called", default=None)


def error_category(reason):
    """Stable diagnostic category; validation must never look like a connection failure."""
    if reason.endswith("Timeout") or reason in ("TimeoutError", "agent_deadline", "agent_generation_budget", "conversation_budget"):
        return "timeout"
    if reason in ("ConnectError", "NetworkError", "ReadError", "WriteError", "ProxyError", "RemoteProtocolError"):
        return "network"
    if reason.startswith("http_") or reason == "ollama_model_missing":
        return "http"
    if reason in ("invalid_provider_config", "openrouter_key_missing", "gemini_key_missing"):
        return "configuration"
    if reason.startswith(("model_content", "response_envelope")):
        return "response"
    if reason.startswith(("position_", "conversation_", "fact_", "guided_", "discussion_",
                          "synthesis_", "specialist_", "defense_", "fight_", "selection_", "agent_")):
        return "validation"
    return "provider"


def provider_error(provider, reason):
    label = {"ollama": "Ollama", "openrouter": "OpenRouter", "gemini": "Gemini"}.get(provider, "Coach")
    if reason == "agent_deadline":
        return "Le budget de planification est épuisé : aucune explication rédigée par le modèle n’a pu être validée. Vous pouvez réessayer."
    if error_category(reason) == "validation":
        return f"{label} a répondu, mais l’explication a été rejetée par les contrôles de validation. Vous pouvez reformuler ou réessayer."
    if error_category(reason) == "response":
        return f"{label} a répondu, mais le format de sa réponse est inexploitable. Vous pouvez réessayer."
    if reason == "openrouter_key_missing":
        return "La clé OpenRouter manque. Renseignez OPENROUTER_API_KEY dans le fichier .env de test et redémarrez le serveur."
    if reason == "gemini_key_missing":
        return "Renseignez GEMINI_API_KEY et GEMINI_MODEL, puis redémarrez le serveur."
    if reason == "ollama_model_missing":
        return "Le modèle Ollama configuré est introuvable. Vérifiez ollama list et la valeur de OLLAMA_MODEL."
    if reason == "ConnectError":
        if provider == "ollama":
            return "Impossible de joindre Ollama. Démarrez son serveur et vérifiez OLLAMA_URL."
        return f"Impossible de joindre {label}. Vérifiez la connexion réseau du serveur."
    if error_category(reason) == "timeout":
        return f"{label} a dépassé le délai d’attente. Vous pouvez réessayer."
    if reason == "invalid_provider_config":
        return "Vérifiez l’adresse, le nom du modèle et le délai configurés pour ce fournisseur."
    messages = {
        "http_400": "La requête a été refusée. Vérifiez les paramètres et les formats pris en charge par le modèle.",
        "http_401": "L’authentification a échoué. Vérifiez la clé d’accès configurée.",
        "http_402": "Le crédit ou la limite de dépense OpenRouter est insuffisant.",
        "http_403": "L’accès est refusé. Vérifiez les droits et les restrictions du fournisseur.",
        "http_404": "Le point d’accès ou le modèle demandé est introuvable.",
        "http_429": "Le quota ou la limite de requêtes est atteint. Attendez avant de réessayer.",
        "http_503": "Le service ou le modèle est temporairement indisponible.",
    }
    return f"{label} · " + messages.get(reason, "La génération a échoué ou la réponse n’a pas passé la validation du coach.")


def public_answer(answer, requested):
    source = answer["source"]
    failed = source == "repli local"
    used = source if source in ("ollama", "openrouter", "gemini") else "local" if source == "local" else None
    result = {
        "provider_requested": requested, "provider_called": provider_called.get(),
        "provider_used": used, "model": model_used.get() if used in ("ollama", "openrouter", "gemini") else None,
        "status": "provider_error" if failed else "analysis_error" if used is None else "ok",
    }
    if failed:
        reason = answer.get("fallback_reason") or "selection_rejected"
        return {**result, **({"direct_analysis": answer["direct_analysis"]} if "direct_analysis" in answer else {}), **({"coaching": answer["coaching"]} if "coaching" in answer else {}),
                **({"validation": answer["validation"]} if "validation" in answer else {}), "source": "erreur fournisseur", "error_code": reason,
                "error_category": error_category(reason),
                "text": provider_error(requested, reason)}
    return {**answer, **result}
