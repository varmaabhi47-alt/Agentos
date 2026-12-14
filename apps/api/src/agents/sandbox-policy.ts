export type SandboxLanguage = 'javascript' | 'python';

export interface SandboxExecutionRequest {
  taskId: string;
  language: SandboxLanguage;
  source: string;
  timeoutMs?: number;
  maxOutputBytes?: number;
  secrets?: never;
}

export interface SandboxExecutionResult {
  stdout: string;
  stderr: string;
  exitCode: number;
  durationMs: number;
  truncated: boolean;
  timedOut?: boolean;
}

export interface SandboxExecutionPolicy {
  enabled: boolean;
  allowedLanguages: readonly SandboxLanguage[];
  maxSourceBytes: number;
  maxTimeoutMs: number;
  maxOutputBytes: number;
  networkAccess: false;
  secretInjection: false;
  externalActions: false;
}

export const DEFAULT_SANDBOX_POLICY: SandboxExecutionPolicy = {
  enabled: false,
  allowedLanguages: ['javascript', 'python'],
  maxSourceBytes: 32_000,
  maxTimeoutMs: 15_000,
  maxOutputBytes: 20_000,
  networkAccess: false,
  secretInjection: false,
  externalActions: false,
};

export function validateSandboxRequest(
  request: SandboxExecutionRequest,
  policy: SandboxExecutionPolicy = DEFAULT_SANDBOX_POLICY,
): string[] {
  const errors: string[] = [];
  const input = request as unknown as Record<string, unknown>;
  const allowedKeys = new Set(['taskId', 'language', 'source', 'timeoutMs', 'maxOutputBytes']);
  if (Object.keys(input).some((key) => !allowedKeys.has(key))) errors.push('Unsupported sandbox request field.');
  if (Object.prototype.hasOwnProperty.call(input, 'secrets')) errors.push('Secrets cannot be passed to sandbox jobs.');
  if (!policy.enabled) errors.push('Sandbox execution is disabled by policy.');
  if (!/^[a-zA-Z0-9_-]{1,128}$/.test(request.taskId)) errors.push('Invalid task ID.');
  if (!policy.allowedLanguages.includes(request.language)) errors.push('Language is not allowed.');
  if (typeof request.source !== 'string' || !request.source.trim()) errors.push('Source code is required.');
  else if (new TextEncoder().encode(request.source).byteLength > policy.maxSourceBytes) errors.push('Source code exceeds the configured size limit.');
  if (request.timeoutMs !== undefined && (!Number.isInteger(request.timeoutMs) || request.timeoutMs < 100 || request.timeoutMs > policy.maxTimeoutMs)) {
    errors.push('Requested timeout is outside the permitted range.');
  }
  if (request.maxOutputBytes !== undefined && (!Number.isInteger(request.maxOutputBytes) || request.maxOutputBytes < 1 || request.maxOutputBytes > policy.maxOutputBytes)) {
    errors.push('Requested output limit is outside the permitted range.');
  }
  return errors;
}
