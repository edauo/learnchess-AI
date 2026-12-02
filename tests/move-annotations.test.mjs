import assert from "node:assert/strict";
import test from "node:test";
import { annotationDetails, createMoveAnnotations } from "../frontend/move-annotations.mjs";

const flush = () => new Promise((resolve) => setImmediate(resolve));
const move = (id) => ({ id, before: "before-" + id, after: "after-" + id, uci: "e2e4", san: "e4" });
const result = (entry) => ({ move_id: entry.id, fen_before: entry.before, fen_after: entry.after, move: entry,
  label: "Excellent coup", cpl: 0, score: 1, symbol: "!", explanation: "Test" });

test("les coups rapides sont mis en file et l’annotation reste liée à chaque entrée", async () => {
  const requests = [];
  const updated = [];
  const annotations = createMoveAnnotations((entry) => new Promise((resolve) => requests.push({ entry, resolve })),
    (entry) => updated.push(entry.id));
  const first = move(1);
  const second = move(2);
  annotations.setTimeline([first, second]);
  annotations.enqueue(first);
  annotations.enqueue(second);
  assert.equal(requests.length, 1);
  assert.equal(first.annotation, undefined);
  requests[0].resolve(result(first));
  await flush();
  assert.equal(requests.length, 2);
  requests[1].resolve(result(second));
  await flush();
  annotations.setTimeline([first, second]); // La navigation conserve le même historique.
  assert.deepEqual(updated, [1, 2]);
  assert.equal(first.annotation.symbol, "!");
  assert.equal(second.annotation.symbol, "!");
  assert.match(annotationDetails(first.annotation), /0 centipions.*\+1/);
});

test("une nouvelle branche ignore le résultat d’un coup retiré et rejette un FEN incohérent", async () => {
  const requests = [];
  const updated = [];
  const annotations = createMoveAnnotations((entry, signal) => new Promise((resolve) =>
    requests.push({ entry, signal, resolve })), (entry) => updated.push(entry.id));
  const old = move(1);
  const next = move(2);
  annotations.setTimeline([old]);
  annotations.enqueue(old);
  annotations.setTimeline([next]);
  annotations.enqueue(next);
  assert.equal(requests[0].signal.aborted, true);
  requests[0].resolve(result(old));
  await flush();
  requests[1].resolve({ ...result(next), fen_after: old.after });
  await flush();
  assert.equal(old.annotation, undefined);
  assert.deepEqual(updated, [2]);
  assert.match(next.annotation.error, /incohérent/);
});

test("la notification de calcul devient une annotation puis disparaît après 2,5 secondes", async (t) => {
  const classes = new Set();
  const attributes = new Map();
  const notice = {
    classList: { add: (key) => classes.add(key), remove: (...keys) => keys.forEach((key) => classes.delete(key)),
      toggle: (key, enabled) => enabled ? classes.add(key) : classes.delete(key) },
    style: { setProperty: (key, value) => attributes.set(key, value) },
    setAttribute: (key, value) => attributes.set(key, value),
    removeAttribute: (key) => attributes.delete(key),
  };
  const text = { textContent: "" };
  const elements = { "move-notice": notice, "move-notice-text": text, "move-notice-icon": notice };
  globalThis.document = { getElementById: (id) => elements[id] };
  t.after(() => delete globalThis.document);
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const { showMoveNotice, hideMoveNotice } = await import("../frontend/move-notice.js");
  showMoveNotice();
  assert.equal(text.textContent, "Analyse du coup…");
  assert.ok(classes.has("loading"));
  showMoveNotice({ kind: "good", color: "#3498DB", symbol: "✓", label: "Bon coup" });
  assert.equal(text.textContent, "✓ Bon coup");
  assert.ok(classes.has("visible"));
  assert.ok(!classes.has("loading"));
  t.mock.timers.tick(2499);
  assert.ok(classes.has("visible"));
  t.mock.timers.tick(1);
  assert.ok(!classes.has("visible"));
  assert.equal(attributes.get("aria-hidden"), "true");
  hideMoveNotice();
});
