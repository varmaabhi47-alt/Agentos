import type { ExecutionPlan } from './types';

export interface ClaimedTask {
  id: string;
  description: string;
  attempts: number;
  max_attempts: number;
  lease_token: string;
  lease_expires_at: string;
  plan_json: string | null;
}

interface D1Like {
  prepare(query: string): {
    bind(...values: unknown[]): {
      first<T = unknown>(): Promise<T | null>;
      run<T = unknown>(): Promise<{ meta: { changes: number } }>;
    };
  };
}

async function addEvent(db: D1Like, taskId: string, eventType: string, details: Record<string, unknown> = {}) {
  await db.prepare(
    'INSERT INTO task_events (id, task_id, event_type, details_json) VALUES (?, ?, ?, ?)',
  ).bind(crypto.randomUUID(), taskId, eventType, JSON.stringify(details)).run();
}

/** Atomically claims at most one eligible task. No task code is executed here. */
export async function claimNextTask(db: D1Like, leaseSeconds = 300): Promise<ClaimedTask | null> {
  const safeLease = Math.max(60, Math.min(900, Math.floor(leaseSeconds)));
  const leaseToken = crypto.randomUUID();
  const now = new Date();
  const nowIso = now.toISOString();
  // Recover work abandoned by a crashed worker. Cancellation wins over retry.
  await db.prepare(\`INSERT INTO task_events (id, task_id, event_type, details_json) SELECT lower(hex(randomblob(16))), id, 'task.lease_expired', '{}' FROM tasks WHERE status = 'running' AND lease_expires_at <= ?\`).bind(nowIso).run();
  await db.prepare(\`UPDATE tasks SET status = CASE WHEN cancel_requested = 1 THEN 'cancelled' WHEN attempts >= max_attempts THEN 'failed' ELSE 'queued' END, finished_at = CASE WHEN cancel_requested = 1 OR attempts >= max_attempts THEN ? ELSE finished_at END, retry_after_at = CASE WHEN cancel_requested = 0 AND attempts < max_attempts THEN ? ELSE retry_after_at END, lease_token = NULL, lease_expires_at = NULL, last_error = CASE WHEN cancel_requested = 1 THEN 'Cancellation observed after lease expiry.' ELSE 'Worker lease expired before completion.' END, updated_at = ? WHERE status = 'running' AND lease_expires_at <= ?\`).bind(nowIso, nowIso, nowIso, nowIso).run();
  const leaseUntil = new Date(now.getTime() + safeLease * 1000).toISOString();

  const task = await db.prepare(`
    UPDATE tasks
       SET status = 'running',
           attempts = attempts + 1,
           lease_token = ?,
           lease_expires_at = ?,
           started_at = COALESCE(started_at, ?),
           updated_at = ?
     WHERE id = (
       SELECT id FROM tasks
        WHERE status = 'queued'
          AND attempts < max_attempts
          AND cancel_requested = 0
          AND (retry_after_at IS NULL OR retry_after_at <= ?)
        ORDER BY created_at ASC
        LIMIT 1
     )
       AND status = 'queued'
    RETURNING id, description, attempts, max_attempts, lease_token, lease_expires_at, plan_json
  `).bind(leaseToken, leaseUntil, nowIso, nowIso, nowIso).first<ClaimedTask>();

  if (task) await addEvent(db, task.id, 'task.claimed', { attempt: task.attempts, leaseExpiresAt: leaseUntil });
  return task;
}

export async function extendTaskLease(db: D1Like, id: string, leaseToken: string, leaseSeconds = 300): Promise<boolean> {
  const until = new Date(Date.now() + Math.max(60, Math.min(900, Math.floor(leaseSeconds))) * 1000).toISOString();
  const result = await db.prepare(
    "UPDATE tasks SET lease_expires_at = ?, updated_at = ? WHERE id = ? AND lease_token = ? AND status = 'running' AND cancel_requested = 0",
  ).bind(until, new Date().toISOString(), id, leaseToken).run();
  if (result.meta.changes) await addEvent(db, id, 'task.lease_extended', { leaseExpiresAt: until });
  return result.meta.changes > 0;
}

export async function completeTask(db: D1Like, id: string, leaseToken: string, resultSummary: string): Promise<boolean> {
  const now = new Date().toISOString();
  const result = await db.prepare(
    "UPDATE tasks SET status = 'completed', finished_at = ?, updated_at = ?, lease_token = NULL, lease_expires_at = NULL, last_error = NULL WHERE id = ? AND lease_token = ? AND status = 'running' AND cancel_requested = 0",
  ).bind(now, now, id, leaseToken).run();
  if (result.meta.changes) await addEvent(db, id, 'task.completed', { resultSummary: resultSummary.slice(0, 2000) });
  return result.meta.changes > 0;
}

export async function failTask(db: D1Like, id: string, leaseToken: string, errorMessage: string): Promise<'retried' | 'failed' | 'cancelled' | 'stale'> {
  const row = await db.prepare(
    'SELECT attempts, max_attempts, cancel_requested FROM tasks WHERE id = ? AND lease_token = ? AND status = ?',
  ).bind(id, leaseToken, 'running').first<{ attempts: number; max_attempts: number; cancel_requested: number }>();
  if (!row) return 'stale';

  const now = new Date();
  const nowIso = now.toISOString();
  const message = errorMessage.slice(0, 1000);
  if (row.cancel_requested) {
    await db.prepare(
      "UPDATE tasks SET status = 'cancelled', finished_at = ?, updated_at = ?, lease_token = NULL, lease_expires_at = NULL, last_error = ? WHERE id = ? AND lease_token = ? AND status = 'running'",
    ).bind(nowIso, nowIso, message, id, leaseToken).run();
    await addEvent(db, id, 'task.cancelled', { reason: 'Cancellation was requested during execution.' });
    return 'cancelled';
  }

  if (row.attempts < row.max_attempts) {
    const delayMs = Math.min(60_000 * (2 ** Math.max(0, row.attempts - 1)), 15 * 60_000);
    const retryAt = new Date(now.getTime() + delayMs).toISOString();
    const result = await db.prepare(
      "UPDATE tasks SET status = 'queued', retry_after_at = ?, updated_at = ?, lease_token = NULL, lease_expires_at = NULL, last_error = ? WHERE id = ? AND lease_token = ? AND status = 'running'",
    ).bind(retryAt, nowIso, message, id, leaseToken).run();
    if (!result.meta.changes) return 'stale';
    await addEvent(db, id, 'task.retry_scheduled', { retryAt, attempt: row.attempts, error: message });
    return 'retried';
  }

  const result = await db.prepare(
    "UPDATE tasks SET status = 'failed', finished_at = ?, updated_at = ?, lease_token = NULL, lease_expires_at = NULL, last_error = ? WHERE id = ? AND lease_token = ? AND status = 'running'",
  ).bind(nowIso, nowIso, message, id, leaseToken).run();
  if (!result.meta.changes) return 'stale';
  await addEvent(db, id, 'task.failed', { attempt: row.attempts, error: message });
  return 'failed';
}

export async function requestTaskCancellation(db: D1Like, id: string): Promise<boolean> {
  const result = await db.prepare(
    "UPDATE tasks SET cancel_requested = 1, status = CASE WHEN status = 'queued' THEN 'cancelled' ELSE status END, finished_at = CASE WHEN status = 'queued' THEN ? ELSE finished_at END, updated_at = ? WHERE id = ? AND status IN ('queued', 'running')",
  ).bind(new Date().toISOString(), new Date().toISOString(), id).run();
  if (result.meta.changes) await addEvent(db, id, 'task.cancellation_requested');
  return result.meta.changes > 0;
}
