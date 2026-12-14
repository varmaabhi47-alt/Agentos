export type SandboxLanguage = "javascript" | "python";

export interface SandboxExecutionRequest {
  taskId: string;
  language: SandboxLanguage;
  source: string;
  timeoutMs?: number;
  maxOutputBytes?: number;
}

export const SANDBOX_EXECUTION_POLICY = {
  enabled: true,
  allowedLanguages: ["javascript", "python"] as const,
  maxSourceBytes: 32_000,
  maxTimeoutMs: 15_000,
  maxOutputBytes: 20_000,
  networkAccess: false as const,
  secretInjection: false as const,
  externalActions: false as const,
};

export function validateSandboxRequest(request: Record<string, unknown>): string[] {
  const errors: string[] = [];
  const allowedKeys = new Set(["taskId", "language", "source", "timeoutMs", "maxOutputBytes"]);
  if (Object.keys(request).some((key) => !allowedKeys.has(key))) errors.push("Unsupported sandbox request field.");
  if (Object.prototype.hasOwnProperty.call(request, "secrets")) errors.push("Secrets cannot be passed to sandbox jobs.");
  if (!SANDBOX_EXECUTION_POLICY.enabled) errors.push("Sandbox execution is disabled by policy.");
  if (typeof request.taskId !== "string" || !/^[a-zA-Z0-9_-]{1,128}$/.test(request.taskId)) {
    errors.push("Invalid task ID.");
  }
  if (typeof request.language !== "string" ||
      !SANDBOX_EXECUTION_POLICY.allowedLanguages.includes(request.language as SandboxLanguage)) {
    errors.push("Language is not allowed.");
  }
  if (typeof request.source !== "string" || !request.source.trim()) {
    errors.push("Source code is required.");
  } else if (new TextEncoder().encode(request.source).byteLength > SANDBOX_EXECUTION_POLICY.maxSourceBytes) {
    errors.push("Source code exceeds the configured size limit.");
  }
  if (request.timeoutMs !== undefined &&
      (typeof request.timeoutMs !== "number" || !Number.isInteger(request.timeoutMs) ||
       request.timeoutMs < 100 || request.timeoutMs > SANDBOX_EXECUTION_POLICY.maxTimeoutMs)) {
    errors.push("Requested timeout is outside the permitted range.");
  }
  if (request.maxOutputBytes !== undefined &&
      (typeof request.maxOutputBytes !== "number" || !Number.isInteger(request.maxOutputBytes) ||
       request.maxOutputBytes < 1 || request.maxOutputBytes > SANDBOX_EXECUTION_POLICY.maxOutputBytes)) {
    errors.push("Requested output limit is outside the permitted range.");
  }
  return errors;
}
