export function createMoveAnnotations(request, onUpdate) {
  let active = null;
  let queue = [];
  let timeline = [];

  async function drain() {
    if (active) return;
    const entry = queue.shift();
    if (!entry) return;
    const controller = new AbortController();
    active = { entry, controller };
    try {
      const result = await request(entry, controller.signal);
      if (!controller.signal.aborted && timeline.includes(entry)) {
        const matches = result.move_id === entry.id && result.fen_before === entry.before &&
          result.fen_after === entry.after && result.move.uci === entry.uci && result.move.san === entry.san;
        entry.annotation = matches ? result : { error: "Résultat de classification incohérent." };
        onUpdate(entry);
      }
    } catch (error) {
      if (!controller.signal.aborted && timeline.includes(entry)) {
        entry.annotation = { error: error.message };
        onUpdate(entry);
      }
    } finally {
      active = null;
      void drain();
    }
  }

  return {
    setTimeline(next) {
      timeline = next;
      queue = queue.filter((entry) => timeline.includes(entry));
      if (active && !timeline.includes(active.entry)) active.controller.abort();
    },
    enqueue(entry) {
      if (!timeline.includes(entry) || active?.entry === entry || queue.includes(entry)) return;
      queue.push(entry);
      void drain();
    },
  };
}

export function annotationDetails(value) {
  if (!value) return "";
  if (value.error) return value.error;
  const cpl = value.cpl === null ? "CPL non chiffré (mat)" : value.cpl + " centipions";
  const score = new Intl.NumberFormat("fr-FR", { signDisplay: "exceptZero" }).format(value.score);
  return [value.label, cpl, "Score " + score, value.explanation].join(" · ");
}
