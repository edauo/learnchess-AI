export function isCurrent(response, current) {
  return response.revision === current.revision && response.fen === current.fen &&
    response.game_id === current.game_id && response.ply === current.ply;
}

export function evaluationView(score) {
  if (!score) return { label: "—", description: "Évaluation en attente", percent: 50 };
  if (score.mate !== null) {
    const label = score.mate === 0 ? "Mat · " + score.winner : "M" + Math.abs(score.mate) + " · " + score.winner;
    return { label, description: label, percent: score.winner === "Blancs" ? 100 : 0 };
  }
  const pawns = score.cp / 100;
  const label = (pawns > 0 ? "+" : "") + pawns.toFixed(2).replace(".", ",");
  return { label, description: label + " pion(s), point de vue des Blancs", percent: 50 + 49 * Math.tanh(pawns / 4) };
}

export function notation(line) {
  return line.map((step) => step.number + (step.white ? ". " : "… ") + step.san).join(" ");
}
