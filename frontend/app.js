import { conversationSession } from "./coach-session.mjs";
import { isCurrent, evaluationView, notation } from "./position.mjs";
import { providerLabel } from "./provider.mjs";
import { rememberTurn, sameConversation } from "./dialogue.mjs";
import { showPerformance } from "./performance.js";
import { annotationDetails, createMoveAnnotations } from "./move-annotations.mjs";
import { hideMoveNotice, showMoveNotice } from "./move-notice.js";

const byId = (id) => document.getElementById(id);
const board = byId("board");
const fen = byId("fen");
const chat = byId("chat");
const promotion = byId("promotion");
const symbols = { K: "♚", Q: "♛", R: "♜", B: "♝", N: "♞", P: "♟" };
const names = { K: "roi", Q: "dame", R: "tour", B: "fou", N: "cavalier", P: "pion" };
const outcomes = {
  CHECKMATE: "Échec et mat", STALEMATE: "Pat", INSUFFICIENT_MATERIAL: "Matériel insuffisant",
  SEVENTYFIVE_MOVES: "Règle des 75 coups", FIVEFOLD_REPETITION: "Quintuple répétition",
  FIFTY_MOVES: "Règle des 50 coups", THREEFOLD_REPETITION: "Triple répétition",
  RESIGNATION: "Abandon", DECLARED_RESULT: "Résultat déclaré",
};

let state;
let timeline = [];
let cursor = 0;
let revision = 0;
let pending = false;
let selected = "";
let dragged = "";
let analysisTimer;
let coachHidesSolution = false;
let analysing = false;
let asking = false;
let followup = "";
let dialogue = [];
let hintLevel = 0;
let view = "play";
let engineRequest;
let engineFailed = false;
let coachRequest;
let gamesOffset = 0;
let gamesListRequest;
let performanceGame;
let moveId = 0;
let noticedEntry = null;
const annotations = createMoveAnnotations(
  (entry, signal) => request("move-annotation", { ...entry.position, move: entry.uci, move_id: entry.id }, signal),
  (entry) => {
    const chip = byId("history").querySelector(`[data-move-id="${entry.id}"]`);
    if (chip) renderAnnotation(chip, entry);
    if (timeline[cursor - 1] === entry) renderMoveDetails();
    if (noticedEntry === entry && timeline[cursor - 1] === entry && state.fen === entry.after) {
      showMoveNotice(entry.annotation);
    }
  },
);

function engineTurn() {
  return state?.game.mode === "engine" && state.white !== (state.game.player === "white");
}

async function request(path, payload, signal) {
  const response = await fetch("/api/" + path, payload === undefined ? { signal } : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload), signal,
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(typeof data.detail === "string" ? data.detail : "La requête n’a pas pu être traitée.");
  }
  return data;
}

function payload() {
  return { start: state.start, moves: state.game.moves.slice(0, cursor), revision };
}

function humanCanPlay() {
  return view === "play" && state && !pending && !state.outcome &&
    state.game.status === "ongoing" && !state.game.imported &&
    (state.game.mode === "local" || cursor === timeline.length && !engineTurn());
}

function changeView(next) {
  view = next;
  byId("games-panel").hidden = next !== "history";
  byId("game-layout").hidden = next === "history";
  byId("game-settings").hidden = next !== "play";
  byId("fen-form").querySelector("button").hidden = next !== "play";
  fen.readOnly = next !== "play";
  for (const [name, id] of [["play", "play-tab"], ["history", "games-tab"], ["review", "review-tab"]]) {
    if (next === name) byId(id).setAttribute("aria-current", "page");
    else byId(id).removeAttribute("aria-current");
  }
}

function updateButtons() {
  byId("first").disabled = byId("previous").disabled = pending || cursor === 0;
  byId("last").disabled = byId("next").disabled = pending || cursor >= timeline.length;
  byId("send").disabled = pending || asking || !state;
  byId("resign").disabled = pending;
  byId("claim-draw").disabled = pending;
  byId("reset").disabled = pending;
  byId("review-tab").disabled = pending || !state;
  byId("play-tab").disabled = byId("games-tab").disabled = pending;
}

function renderBoard() {
  board.replaceChildren();
  const last = state.history.at(-1)?.uci || "";
  const legal = humanCanPlay() ? state.legal : [];
  const flipped = state.game.player === "black";
  const targets = legal.filter((uci) => uci.startsWith(selected)).map((uci) => uci.slice(2, 4));
  for (let row = 0; row < 8; row++) {
    for (let column = 0; column < 8; column++) {
      const file = "abcdefgh"[flipped ? 7 - column : column];
      const rank = flipped ? row + 1 : 8 - row;
      const square = file + rank;
      const piece = state.pieces[square];
      const button = document.createElement("button");
      button.type = "button";
      button.className = "square " + ((row + column) % 2 ? "dark" : "light");
      button.dataset.square = square;
      button.setAttribute("aria-label", piece ? square + " · " + names[piece.toUpperCase()] + (piece === piece.toUpperCase() ? " blanc" : " noir") : square);
      if (last.slice(0, 2) === square || last.slice(2, 4) === square) button.classList.add("last");
      if (state.check === square) button.classList.add("check");
      if (selected === square) button.classList.add("selected");
      if (selected && targets.includes(square)) button.classList.add(piece ? "capture-target" : "target");
      if (piece) {
        const figure = document.createElement("span");
        figure.className = "piece " + (piece === piece.toUpperCase() ? "white-piece" : "black-piece");
        figure.textContent = symbols[piece.toUpperCase()];
        figure.setAttribute("aria-hidden", "true");
        button.append(figure);
        button.draggable = legal.some((uci) => uci.startsWith(square));
      }
      if (column === 0 || row === 7) {
        for (const [show, label, edge] of [[column === 0, rank, "rank"], [row === 7, file, "file"]]) {
          if (!show) continue;
          const coordinate = document.createElement("span");
          coordinate.className = "coordinate " + edge;
          coordinate.textContent = label;
          coordinate.setAttribute("aria-hidden", "true");
          button.append(coordinate);
        }
      }
      board.append(button);
    }
  }
}

function renderAnnotation(chip, move) {
  const annotation = move.annotation;
  chip.title = annotationDetails(annotation);
  chip.querySelector(".move-annotation")?.remove();
  if (annotation?.symbol) {
    const symbol = document.createElement("span");
    symbol.className = "move-annotation";
    symbol.style.setProperty("--move-color", annotation.color);
    symbol.textContent = annotation.symbol;
    chip.append(symbol);
  }
}

function renderMoveDetails() {
  const details = byId("move-details");
  details.textContent = annotationDetails(timeline[cursor - 1]?.annotation);
  details.hidden = !details.textContent;
}

function renderState() {
  renderBoard();
  const result = outcomes[state.outcome] || "Partie terminée";
  const side = state.white ? "Blancs" : "Noirs";
  const live = view === "play" && !state.game.imported && state.game.status === "ongoing" && cursor === timeline.length;
  byId("turn").textContent = state.outcome
    ? result + (state.winner ? " · Victoire des " + state.winner : " · Nulle")
    : "Trait aux " + side + (state.check ? " · Échec" : "") + (live && engineRequest ? " · Stockfish réfléchit…" : "");
  fen.value = state.fen;
  byId("resign").hidden = !live;
  byId("claim-draw").hidden = !live || engineTurn() || !state.can_claim_draw;
  byId("retry-engine").hidden = !live || !engineTurn() || !engineFailed;
  byId("game-label").textContent = (view === "review" ? "Revue · " : "") +
    (state.game.mode === "engine" ? "Stockfish niveau " + state.game.level + " · vous jouez les " +
      (state.game.player === "white" ? "Blancs" : "Noirs") : state.game.imported ? "PGN importé" : "Deux joueurs locaux");
  byId("export-game").href = "/api/games/" + state.game.id + "/pgn";
  byId("export-game").hidden = false;
  const history = byId("history");
  history.replaceChildren();
  if (!timeline.length) {
    const empty = document.createElement("span");
    empty.className = "muted";
    empty.textContent = "Aucun coup joué";
    history.append(empty);
  }
  timeline.forEach((move, index) => {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.textContent = notation([move]);
    chip.dataset.moveId = move.id;
    renderAnnotation(chip, move);
    if (cursor === index + 1) chip.setAttribute("aria-current", "step");
    chip.addEventListener("click", () => navigate(index + 1));
    history.append(chip);
  });
  renderMoveDetails();
  updateButtons();
}

function invalidateContext() {
  revision++;
  coachRequest?.abort();
  coachRequest = null;
  asking = false;
  engineRequest?.abort();
  engineRequest = null;
  selected = "";
  dragged = "";
  hintLevel = 0;
}

function receive(next, targetView, annotateMove) {
  const sameGame = sameConversation(state?.game.id, next.game.id);
  if (!sameGame) {
    followup = "";
    dialogue = [];
    const introduction = document.createElement("p");
    introduction.className = "muted";
    introduction.textContent = "Posez une question sur la position affichée ou indiquez un coup à examiner.";
    chat.replaceChildren(introduction);
  }
  timeline = next.timeline.map((item, index) => {
    const old = sameGame ? timeline[index] : null;
    const entry = old?.uci === item.uci ? old : {
      ...item, id: ++moveId, position: { game_id: next.game.id, start: next.start, moves: next.game.moves.slice(0, index) },
    };
    if (next.annotations[index + 1]) entry.annotation = next.annotations[index + 1];
    return entry;
  });
  state = next;
  cursor = next.ply;
  changeView(targetView);
  if (targetView === "play") {
    try { localStorage.setItem("learnchess.test.game", next.game.id); } catch { /* Navigation remains available. */ }
  }
  engineFailed = false;
  annotations.setTimeline(timeline);
  noticedEntry = annotateMove ? timeline[cursor - 1] : null;
  hideMoveNotice();
  if (noticedEntry && !noticedEntry.annotation) {
    showMoveNotice();
    annotations.enqueue(noticedEntry);
  }
  const completedGame = next.game.status === "ongoing" ? null : next.game.id;
  if (completedGame !== performanceGame) {
    performanceGame = completedGame;
    showPerformance(completedGame ? { game_id: completedGame } : null);
  }
  renderState();
  renderAnalysis(null, "Analyse en cours…");
  scheduleAnalysis();
}

async function change(path, data, targetView, { annotateMove = false } = {}) {
  if (pending) return;
  invalidateContext();
  pending = true;
  updateButtons();
  byId("board-error").textContent = "";
  try {
    const next = await request(path, data);
    receive(next, targetView, annotateMove);
    return true;
  } catch (error) {
    byId(view === "history" ? "games-status" : "board-error").textContent = error.message;
    return false;
  } finally {
    pending = false;
    if (state && view !== "history") renderState();
    updateButtons();
  }
}

async function load(start) {
  const mode = byId("game-mode").value;
  if (!byId("game-settings").reportValidity()) return;
  if (await change("games", {
    ...(start ? { start } : {}), mode,
    player: byId("player-color").value, level: Number(byId("engine-level").value),
  }, "play")) void playEngine();
}

async function navigate(index) {
  if (!state || index < 0 || index > timeline.length || index === cursor) return;
  if (await change("games/" + state.game.id + "?ply=" + index, undefined, view)) void playEngine();
}

async function openGame(key, targetView) {
  const path = "games/" + key + (targetView === "review" ? "?ply=0" : "");
  if (await change(path, undefined, targetView)) {
    if (targetView === "play") {
      byId("game-mode").value = state.game.mode;
      byId("player-color").value = state.game.player || "white";
      byId("engine-level").value = state.game.level ?? 10;
      showSettings();
      if (timeline.length && !timeline.at(-1).annotation) annotations.enqueue(timeline.at(-1));
      void playEngine();
    }
  }
}

async function playEngine() {
  if (!state || view !== "play" || pending || engineRequest || !engineTurn() || state.game.imported ||
      cursor !== timeline.length || state.game.status !== "ongoing") return;
  const { id, revision: gameRevision } = state.game;
  const context = { game_id: id, ply: cursor, revision, fen: state.fen };
  const controller = new AbortController();
  engineRequest = controller;
  engineFailed = false;
  byId("board-error").textContent = "";
  renderState();
  try {
    const data = await request("games/" + id + "/engine", { revision: gameRevision }, controller.signal);
    if (controller.signal.aborted || !isCurrent(context, visibleContext()) ||
        data.game_id !== id || data.revision !== gameRevision) return;
    engineRequest = null;
    engineFailed = !await change("games/" + id + "/moves", {
      revision: gameRevision, move: data.move, proposal: data.proposal,
    }, "play", { annotateMove: true });
    if (engineFailed) renderState();
  } catch (error) {
    if (controller.signal.aborted || !isCurrent(context, visibleContext())) return;
    engineFailed = true;
    byId("board-error").textContent = error.message;
  } finally {
    if (engineRequest === controller) {
      engineRequest = null;
      renderState();
    }
  }
}

async function play(from, to) {
  if (!humanCanPlay()) return false;
  const choices = state.legal.filter((uci) => uci.startsWith(from + to));
  if (!choices.length) return false;
  let move = choices[0];
  if (move.length === 5) {
    const base = revision;
    promotion.returnValue = "";
    promotion.showModal();
    const selection = await new Promise((resolve) =>
      promotion.addEventListener("close", () => resolve(promotion.returnValue), { once: true }));
    move = choices.find((uci) => uci[4] === selection);
    if (!move || revision !== base) return true;
  }
  if (await change("games/" + state.game.id + "/moves", {
    revision: state.game.revision, move, from_ply: cursor,
  }, "play", { annotateMove: true })) void playEngine();
  return true;
}

function visibleContext() {
  return { revision, fen: state?.fen, game_id: state?.game.id, ply: cursor };
}

function scheduleAnalysis() {
  clearTimeout(analysisTimer);
  analysisTimer = setTimeout(analyse, 110);
}

function solutionHidden() {
  return coachHidesSolution || byId("mode").value === "guided";
}

function refreshSolutionVisibility() {
  if (solutionHidden()) {
    byId("analysis-status").textContent = "Variante masquée pour l’indice";
    byId("pv").textContent = "";
  }
  scheduleAnalysis();
}

byId("mode").addEventListener("change", () => {
  coachHidesSolution = false;
  refreshSolutionVisibility();
});

async function analyse() {
  if (analysing || !state || view === "history") return;
  analysing = true;
  const context = { revision, fen: state.fen };
  const hideSolution = solutionHidden();
  try {
    const data = await request("analysis", { ...payload(), hide_solution: hideSolution });
    if (isCurrent(data, { revision, fen: state.fen })) renderAnalysis(data);
  } catch (error) {
    if (isCurrent(context, { revision, fen: state.fen })) renderAnalysis(null, error.message);
  } finally {
    analysing = false;
    if (revision !== context.revision || hideSolution !== solutionHidden()) scheduleAnalysis();
  }
}

function renderAnalysis(data, message) {
  const view = evaluationView(data?.score);
  byId("evaluation").textContent = view.label;
  byId("white-bar").style.width = view.percent + "%";
  byId("meter").setAttribute("aria-label", view.description);
  const hidden = solutionHidden() || data?.solution_hidden;
  byId("analysis-status").textContent = hidden ? "Variante masquée pour l’indice" : message ?? (
    data.line.length ? "Profondeur " + data.depth + " · Meilleur coup calculé " + data.line[0].san : "Position finale"
  );
  byId("pv").textContent = data && !hidden ? notation(data.line) : "";
}

function appendMessage(role, text, context) {
  const item = document.createElement("article");
  item.className = "message " + role;
  const meta = document.createElement("small");
  meta.textContent = context;
  const body = document.createElement("p");
  body.textContent = text;
  item.append(meta, body);
  chat.append(item);
  chat.scrollTop = chat.scrollHeight;
  return item;
}

board.addEventListener("click", async (event) => {
  const square = event.target.closest("[data-square]")?.dataset.square;
  if (!square || !humanCanPlay()) return;
  if (selected && await play(selected, square)) return;
  selected = selected !== square && state.legal.some((move) => move.startsWith(square)) ? square : "";
  renderBoard();
  board.querySelector('[data-square="' + square + '"]').focus();
});
board.addEventListener("dragstart", (event) => {
  const square = event.target.closest("[data-square]")?.dataset.square;
  if (!humanCanPlay() || !square || !state.legal.some((move) => move.startsWith(square))) {
    event.preventDefault();
    return;
  }
  dragged = square;
  event.dataTransfer.setData("text/plain", square);
  event.dataTransfer.effectAllowed = "move";
});
board.addEventListener("dragover", (event) => {
  if (dragged && event.target.closest("[data-square]")) event.preventDefault();
});
board.addEventListener("drop", (event) => {
  event.preventDefault();
  const square = event.target.closest("[data-square]")?.dataset.square;
  if (dragged && square) void play(dragged, square);
  dragged = "";
});
board.addEventListener("dragend", () => { dragged = ""; });
byId("previous").addEventListener("click", () => navigate(cursor - 1));
byId("next").addEventListener("click", () => navigate(cursor + 1));
byId("first").addEventListener("click", () => navigate(0));
byId("last").addEventListener("click", () => navigate(timeline.length));
byId("retry-engine").addEventListener("click", () => playEngine());
function showSettings() {
  const engine = byId("game-mode").value === "engine";
  byId("level-setting").hidden = byId("player-setting").hidden = !engine;
  byId("engine-level").disabled = !engine;
}
byId("game-mode").addEventListener("change", showSettings);
byId("game-settings").addEventListener("submit", (event) => {
  event.preventDefault();
  void load();
});
byId("resign").addEventListener("click", () => {
  if (pending || byId("resign").hidden) return;
  const white = state.game.mode === "engine" ? state.game.player === "white" : state.white;
  if (!window.confirm("Confirmer l’abandon des " + (white ? "Blancs" : "Noirs") + " ?")) return;
  void change("games/" + state.game.id + "/resign", { revision: state.game.revision }, "play");
});
byId("claim-draw").addEventListener("click", () => {
  if (pending || byId("claim-draw").hidden) return;
  const intended = state.draw_claim_now ? undefined : window.prompt(
    "Entrez le coup qui permet de réclamer la nulle, en notation UCI (ex. g1f3).");
  if (intended === null) return;
  void change("games/" + state.game.id + "/claim-draw", {
    revision: state.game.revision, intended: intended?.trim(),
  }, "play");
});
byId("fen-form").addEventListener("submit", (event) => {
  event.preventDefault();
  if (fen.value.trim()) void load(fen.value.trim());
});
byId("play-tab").addEventListener("click", () => {
  if (state && state.game.status === "ongoing" && !state.game.imported) void openGame(state.game.id, "play");
  else void load();
});
byId("review-tab").addEventListener("click", () => {
  if (state) void openGame(state.game.id, "review");
});
byId("games-tab").addEventListener("click", () => {
  if (pending) return;
  invalidateContext();
  changeView("history");
  showPerformance(null);
  performanceGame = null;
  void listGames(0);
});
byId("games-previous").addEventListener("click", () => listGames(gamesOffset - 30));
byId("games-next").addEventListener("click", () => listGames(gamesOffset + 30));
byId("import-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = byId("pgn");
  if (input.value.trim() && await change("games/import", { pgn: input.value }, "history")) {
    input.value = "";
    await openGame(state.game.id, "review");
  }
});

async function listGames(offset) {
  gamesListRequest?.abort();
  const controller = new AbortController();
  gamesListRequest = controller;
  const status = byId("games-status");
  status.textContent = "Chargement des parties…";
  byId("games-previous").disabled = byId("games-next").disabled = true;
  try {
    const { items, total } = await request("games?limit=30&offset=" + offset, undefined, controller.signal);
    if (controller.signal.aborted || view !== "history") return;
    gamesOffset = offset;
    byId("games-previous").disabled = offset === 0;
    byId("games-next").disabled = offset + items.length >= total;
    const list = byId("games-list");
    list.replaceChildren();
    status.textContent = total ? total + " partie(s) sauvegardée(s)" : "Aucune partie sauvegardée.";
    for (const game of items) {
      const row = document.createElement("li");
      const description = document.createElement("span");
      const statusLabel = { ongoing: "En cours", finished: "Terminée", abandoned: "Abandonnée" };
      const opponent = game.mode === "engine" ? "Stockfish niveau " + game.level + ", " +
        (game.player === "white" ? "Blancs" : "Noirs") : game.imported ? "PGN importé" : "Partie locale";
      description.textContent = opponent +
        " · " + (game.imported && game.result === "*" ? "Résultat inconnu" : statusLabel[game.status]) +
        " · " + (game.result === "*" ? "—" : game.result);
      const dates = document.createElement("small");
      dates.textContent = "Créée le " + new Date(game.created).toLocaleString("fr-FR") +
        " · Modifiée le " + new Date(game.updated).toLocaleString("fr-FR");
      description.append(document.createElement("br"), dates);
      row.append(description);
      for (const [label, target] of [["Revoir", "review"], ["Reprendre", "play"]]) {
        if (target === "play" && (game.status !== "ongoing" || game.imported)) continue;
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = label;
        button.addEventListener("click", () => openGame(game.id, target));
        row.append(button);
      }
      list.append(row);
    }
  } catch (error) {
    if (!controller.signal.aborted && view === "history") status.textContent = error.message;
  }
}

byId("chat-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = byId("question");
  const question = input.value.trim();
  if (!question || !state || pending || asking) return;
  const context = visibleContext();
  const label = "Position " + (state.history.at(-1) ? "après " + notation(state.history.slice(-1)) : "de départ");
  const mode = byId("mode").value;
  const provider = byId("provider").value;
  const sessionKey = "learnchess.hybrid." + (context.game_id || "general");
  const conversationId = conversationSession(sessionKey);
  const isHint = /indice|guide-moi/i.test(question);
  const generic = /^(donne|montre|dis).{0,15}(la réponse|la solution|un indice|un autre indice)[ .?!]*$/i.test(question);
  hintLevel = isHint ? Math.min(3, hintLevel + 1) : 0;
  appendMessage("user", question, label).title = context.fen;
  input.value = "";
  await sendCoach({ ...payload(), game_id: context.game_id, ply: cursor,
    white: state.white, last_move: state.history.at(-1)?.uci ?? null, historical: view === "review",
    coach_mode: byId("coach-mode")?.value || "baseline", conversation_id: conversationId,
    question, mode, provider, followup, history: dialogue, hint: hintLevel || 1 },
    context, label, generic);
});

async function sendCoach(query, context, label, generic) {
  coachHidesSolution = /indice|guide.moi|\bhint\b|sans.{0,30}(?:coup|solution|variante)|(?:ne|pas).{0,35}(?:solution|meilleur coup)/i.test(query.question);
  refreshSolutionVisibility();
  const controller = new AbortController();
  coachRequest = controller;
  asking = true;
  updateButtons();
  const waiting = appendMessage("assistant", "Analyse de la question…", label);
  try {
    const data = await request("coach", query, controller.signal);
    if (!controller.signal.aborted && isCurrent(data, visibleContext())) {
      if (coachHidesSolution !== data.solution_hidden) {
        coachHidesSolution = Boolean(data.solution_hidden);
        refreshSolutionVisibility();
      }
      const elapsed = Number.isFinite(data.latency_ms) ? ` · ${data.latency_ms} ms` : "";
      const message = appendMessage("assistant", data.text, label + " · " + providerLabel(data) + elapsed);
      message.title = context.fen;
      if (data.status === "provider_error") {
        const actions = document.createElement("div");
        actions.className = "field-row provider-actions";
        for (const [caption, provider] of [["Réessayer", query.provider], ["Utiliser l’analyse locale", "local"]]) {
          const button = document.createElement("button");
          button.type = "button";
          button.textContent = caption;
          button.addEventListener("click", () => {
            if (asking || pending) return;
            if (!isCurrent(context, visibleContext()) || query.history !== dialogue) {
              actions.textContent = "Le contexte a changé. Renvoyez la question pour reprendre ici.";
              return;
            }
            actions.remove();
            void sendCoach({ ...query, provider }, context, label, generic);
          });
          actions.append(button);
        }
        message.append(actions);
        return;
      }
      if (data.references?.length) {
        const details = document.createElement("details");
        const heading = document.createElement("summary");
        heading.textContent = "Références consultées";
        details.append(heading);
        for (const passage of data.references) {
          const item = document.createElement("p");
          item.textContent = passage.title;
          for (const reference of passage.references) {
            const source = document.createElement(reference.url?.startsWith("https://") ? "a" : "span");
            source.textContent = reference.title;
            if (source instanceof HTMLAnchorElement) {
              source.href = reference.url;
              source.target = "_blank";
              source.rel = "noopener noreferrer";
            }
            item.append(document.createElement("br"), source);
          }
          details.append(item);
        }
        message.append(details);
      }
      if (data.subject) followup = data.subject;
      else if (!generic) followup = query.question;
      dialogue = rememberTurn(dialogue, query, data.text, context);
    }
  } catch (error) {
    if (!controller.signal.aborted && isCurrent(context, visibleContext())) appendMessage("assistant", error.message, label);
  } finally {
    waiting.remove();
    if (coachRequest === controller) {
      coachRequest = null;
      asking = false;
      updateButtons();
    }
  }
}

showSettings();
updateButtons();
let saved;
try { saved = localStorage.getItem("learnchess.test.game"); } catch { /* Private browsing. */ }
if (saved && /^[a-f0-9]{32}$/.test(saved)) void openGame(saved, "play");
else void load();
