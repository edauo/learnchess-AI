const panel = document.getElementById("performance");
const status = document.getElementById("performance-status");
const progress = document.getElementById("performance-progress");
const retry = document.getElementById("performance-retry");
const table = document.getElementById("performance-table");
const format = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 });
let current;

export function showPerformance(game) {
  current?.abort();
  panel.hidden = !game;
  if (game) void load(game);
  retry.onclick = game ? () => void load(game) : null;
}

async function load(game) {
  current?.abort();
  const controller = new AbortController();
  current = controller;
  const { signal } = controller;
  retry.hidden = true;
  table.hidden = true;
  progress.hidden = false;
  progress.removeAttribute("value");
  status.textContent = "Préparation du bilan…";
  async function request(url, options) {
    const response = await fetch(url, { ...options, signal });
    const result = await response.json();
    if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "Bilan indisponible.");
    return result;
  }
  try {
    let job = await request("/api/performance", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(game),
    });
    while (!signal.aborted && (job.status === "queued" || job.status === "running")) {
      status.textContent = job.status === "queued" ? "En attente de Stockfish…" :
        job.progress + " / " + job.total + " coups analysés · profondeur " + job.depth;
      progress.max = Math.max(1, job.total);
      progress.value = job.progress;
      await new Promise((resolve) => setTimeout(resolve, 400));
      if (signal.aborted) return;
      job = await request("/api/performance/" + encodeURIComponent(job.id));
    }
    if (signal.aborted) return;
    if (job.status !== "completed") throw new Error(job.error || "Bilan indisponible.");
    for (const cell of table.querySelectorAll("[data-metric]")) {
      const { side, metric } = cell.dataset;
      const value = job.result[side][metric];
      cell.textContent = value === null ? "—" : format.format(value) + (metric === "accuracy" ? " %" : "");
    }
    status.textContent = job.total
      ? "Profondeur " + job.depth + " · Les cas de mat sont exclus des moyennes et des pénalités."
      : "Aucun coup joué. Estimation indisponible.";
    table.hidden = false;
  } catch (error) {
    if (signal.aborted) return;
    status.textContent = error.message;
    retry.hidden = false;
  } finally {
    if (!signal.aborted) progress.hidden = true;
  }
}
