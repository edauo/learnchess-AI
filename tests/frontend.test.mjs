import assert from "node:assert/strict";
import test from "node:test";
import { evaluationView, isCurrent, notation } from "../frontend/position.mjs";
import { providerLabel } from "../frontend/provider.mjs";
import { rememberTurn, sameConversation } from "../frontend/dialogue.mjs";

test("conserve un dialogue entre positions de la même partie sans mélanger les parties", () => {
  const first = rememberTurn([], { question: "Pourquoi h3 ?" }, "Une idée.", { game_id: "a", fen: "before", ply: 2 });
  const next = rememberTurn(first, { question: "Et maintenant ?" }, "La position a changé.", { game_id: "a", fen: "after", ply: 3 });
  assert.equal(next.length, 2);
  assert.equal(next[0].fen, "before");
  assert.equal(next[1].game_id, "a");
  assert.equal(sameConversation("a", "a"), true);
  assert.equal(sameConversation("a", "b"), false);
  assert.equal(sameConversation(undefined, "b"), false);
});

test("une réponse du coach reste liée à la partie et au demi-coup consultés", () => {
  const visible = { game_id: "first", ply: 8, revision: 22, fen: "same-fen" };
  assert.equal(isCurrent(visible, visible), true);
  for (const change of [{ game_id: "other" }, { ply: 4 }, { revision: 21 }]) {
    assert.equal(isCurrent({ ...visible, ...change }, visible), false);
  }
});
test("affiche séparément le fournisseur demandé, utilisé et le modèle déclaré", () => {
  assert.equal(providerLabel({ provider_requested: "openrouter", provider_used: "openrouter",
    model: "nvidia/nemotron", status: "ok" }), "NVIDIA via OpenRouter · nvidia/nemotron");
  assert.equal(providerLabel({ provider_requested: "ollama", provider_used: null,
    status: "provider_error" }), "Ollama · Échec");
  assert.equal(providerLabel({ provider_requested: "ollama", provider_used: "local",
    status: "ok" }), "Analyse locale · Ollama demandé");
});

test("une réponse contrôlée partiellement n'est pas affichée comme entièrement validée", () => {
  assert.equal(providerLabel({ provider_requested: "openrouter", provider_used: "openrouter",
    model: "nvidia/test", status: "ok", validation: { complete: false } }),
  "NVIDIA via OpenRouter · nvidia/test · Vérification factuelle partielle");
});

test("rejette une ancienne analyse même après retour au même FEN", () => {
  const current = { revision: 9, fen: "FEN A" };
  assert.equal(isCurrent({ revision: 7, fen: "FEN A" }, current), false);
  assert.equal(isCurrent({ revision: 9, fen: "FEN B" }, current), false);
  assert.equal(isCurrent({ ...current, depth: 14 }, current), true);
});

test("oriente la barre selon le score blanc et le gagnant d'un mat", () => {
  assert.equal(evaluationView({ cp: 123, mate: null }).label, "+1,23");
  assert.ok(evaluationView({ cp: 123, mate: null }).percent > 50);
  assert.ok(evaluationView({ cp: -123, mate: null }).percent < 50);
  assert.equal(evaluationView({ cp: 0, mate: null }).percent, 50);
  assert.equal(evaluationView({ mate: 0, winner: "Blancs" }).percent, 100);
  assert.equal(evaluationView({ mate: -2, winner: "Noirs" }).percent, 0);
});

test("affiche une PV commençant par les Noirs avec les bons numéros", () => {
  assert.equal(notation([
    { number: 15, white: false, san: "Qh4+" }, { number: 16, white: true, san: "Kg1" },
  ]), "15… Qh4+ 16. Kg1");
});
import { conversationSession } from '../frontend/coach-session.mjs';

test('le chat reste utilisable sans randomUUID dans un aperçu intégré', () => {
  const environment = { crypto: {}, sessionStorage: { getItem: () => null, setItem() {} } };
  const id = conversationSession('embedded', environment);
  assert.match(id, /^[a-zA-Z0-9_-]{1,100}$/);
  assert.equal(conversationSession('embedded', environment), id);
});

test('le chat conserve sa session même si stockage et crypto sont interdits', () => {
  const environment = {
    get sessionStorage() { throw new Error('SecurityError'); },
    get crypto() { throw new Error('Unavailable'); },
  };
  const id = conversationSession('restricted', environment);
  assert.equal(conversationSession('restricted', environment), id);
  assert.notEqual(conversationSession('another', environment), id);
});

test('le chat restaure une session enregistrée et ignore un identifiant invalide', () => {
  assert.equal(conversationSession('saved', { sessionStorage: { getItem: () => 'existing-session' } }), 'existing-session');
  assert.match(conversationSession('invalid', { sessionStorage: { getItem: () => '<invalid>', setItem() {} } }), /^[a-zA-Z0-9_-]{1,100}$/);
});
