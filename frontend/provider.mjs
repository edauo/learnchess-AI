const names = { local: "Analyse locale", ollama: "Ollama", openrouter: "OpenRouter", gemini: "Gemini" };

export function providerLabel(data) {
  const requested = names[data.provider_requested];
  if (data.status === "provider_error") return requested + " · Échec";
  if (data.status === "analysis_error") return data.source;
  if (data.validation?.complete === false) {
    const used = names[data.provider_used];
    return used + (data.model ? " · " + data.model : "") + " · Vérification factuelle partielle";
  }
  if (data.agent_fallback) return "Analyse locale · Planification indisponible";
  const used = names[data.provider_used];
  if (!used) return data.source;
  const model = data.model ? " · " + data.model : data.provider_used === "local" ? "" : " · Modèle non indiqué";
  return data.provider_requested === data.provider_used
    ? used + model
    : used + model + " · " + requested + " demandé";
}
