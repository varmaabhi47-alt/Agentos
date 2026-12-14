/**
 * Minimal Cloudflare D1 structural types used by AgentOS.
 * Kept local so CI does not depend on a date-pinned workers-types package.
 */
interface D1ResultMeta {
  changes: number;
  last_row_id?: number;
  duration?: number;
}

interface D1Result<T = unknown> {
  results?: T[];
  success: boolean;
  meta: D1ResultMeta;
}

interface D1PreparedStatement {
  bind(...values: unknown[]): D1PreparedStatement;
  first<T = unknown>(columnName?: string): Promise<T | null>;
  all<T = unknown>(): Promise<D1Result<T>>;
  run<T = unknown>(): Promise<D1Result<T>>;
}

interface D1Database {
  prepare(query: string): D1PreparedStatement;
}
