const notice = document.getElementById("move-notice");
const text = document.getElementById("move-notice-text");
const icon = document.getElementById("move-notice-icon");
const paths = {
  brilliant: "M3 8l4-5h10l4 5-9 13zM3 8h18M7 3l5 18 5-18",
  excellent: "m12 3 2.8 5.5 6.2.9-4.5 4.4 1.1 6.2L12 17l-5.6 3 1.1-6.2L3 9.4l6.2-.9z",
  very_good: "m12 3 2.8 5.5 6.2.9-4.5 4.4 1.1 6.2L12 17l-5.6 3 1.1-6.2L3 9.4l6.2-.9z",
  good: "m5 12 4 4L19 6",
  correct: "M5 9h14M5 15h14",
  inaccuracy: "M12 3l9 17H3zM12 9v4m0 3h.01",
  mistake: "M12 3l9 17H3zM12 9v4m0 3h.01",
  blunder: "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20ZM9 9l6 6m0-6-6 6",
  pending: "M12 3a9 9 0 1 1-9 9",
};
let timer;

export function hideMoveNotice() {
  clearTimeout(timer);
  notice.classList.remove("visible", "loading");
  notice.setAttribute("aria-hidden", "true");
}

export function showMoveNotice(result) {
  clearTimeout(timer);
  const loading = !result;
  icon.setAttribute("d", paths[result?.kind] || (loading ? paths.pending : paths.mistake));
  notice.style.setProperty("--move-color", result?.color || "#95A5A6");
  notice.classList.toggle("loading", loading);
  text.textContent = loading ? "Analyse du coup…" :
    result.error ? "Classification indisponible" : result.symbol + " " + result.label;
  notice.removeAttribute("aria-hidden");
  notice.classList.add("visible");
  if (!loading) timer = setTimeout(hideMoveNotice, 2500);
}
