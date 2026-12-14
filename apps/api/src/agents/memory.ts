export interface MemoryEntry {
  id: string;
  scope: string;
  content: string;
  source: string;
  createdAt: string;
}

export interface MemoryStore {
  put(entry: MemoryEntry): Promise<void>;
  search(scope: string, query: string, limit?: number): Promise<MemoryEntry[]>;
}

/**
 * D1-backed memory implementation. Search is intentionally simple keyword matching
 * until an embedding provider and privacy controls are explicitly configured.
 */
export class D1MemoryStore implements MemoryStore {
  constructor(private readonly db: D1Database) {}

  async put(entry: MemoryEntry): Promise<void> {
    await this.db.prepare(
      'INSERT INTO memories (id, scope, content, source, created_at) VALUES (?, ?, ?, ?, ?)',
    ).bind(entry.id, entry.scope, entry.content, entry.source, entry.createdAt).run();
  }

  async search(scope: string, query: string, limit = 10): Promise<MemoryEntry[]> {
    const safeLimit = Math.max(1, Math.min(50, Math.floor(limit)));
    const terms = query.toLowerCase().split(/\s+/).filter(Boolean).slice(0, 8);
    const rows = await this.db.prepare(
      'SELECT id, scope, content, source, created_at FROM memories WHERE scope = ? ORDER BY created_at DESC LIMIT ?',
    ).bind(scope, safeLimit).all<{ id: string; scope: string; content: string; source: string; created_at: string }>();
    return (rows.results || [])
      .map((row) => ({ id: row.id, scope: row.scope, content: row.content, source: row.source, createdAt: row.created_at }))
      .filter((entry) => !terms.length || terms.some((term) => entry.content.toLowerCase().includes(term)));
  }
}