// Conversation identity is a local cache key, not an authentication credential.
const sessions = new Map();

export function conversationSession(key, environment = globalThis) {
  if (sessions.has(key)) return sessions.get(key);
  let storage;
  try {
    storage = environment.sessionStorage;
    const saved = storage?.getItem(key);
    if (typeof saved === 'string' && /^[a-zA-Z0-9_-]{1,100}$/.test(saved)) {
      sessions.set(key, saved);
      return saved;
    }
  } catch { /* Restricted embedded browsers still support in-memory sessions. */ }
  let id;
  try { id = environment.crypto?.randomUUID?.(); } catch { /* Use a portable cache key. */ }
  if (typeof id !== 'string' || !/^[a-zA-Z0-9_-]{1,100}$/.test(id)) {
    id = 'chat-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2) + '-' + sessions.size;
  }
  sessions.set(key, id);
  try { storage?.setItem(key, id); } catch { /* Keep the same ID in memory. */ }
  return id;
}
