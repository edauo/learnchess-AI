// Ephemeral, game-scoped dialogue; positional evidence stays on the server.
export function rememberTurn(history, query, answer, context) {
  return [...history, { question: query.question, answer, fen: context.fen,
    game_id: context.game_id, ply: context.ply }].slice(-12);
}

export function sameConversation(previous, next) {
  return previous != null && previous === next;
}
