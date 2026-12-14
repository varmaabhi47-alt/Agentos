export type SandboxLanguage = "javascript" | "python";

export interface SandboxExecutionRequest {
  taskId: string;
  language: SandboxLanguage;
  source: string;
  timeoutMs?: number;
  maxOutputBytes?: number;
}

const ALLOWED_LANGUAGES: readonly SandboxLanguage[] = ["javascript", "python"];
const MAX_SOURCE_BYTES = 32_000;
const MAX_TIMEOUT_MS = 15_000;
const MAX_OUTPUT_BYTES = 20_000;

export function validateSandboxRequest(request: Record<string, unknown>): string[] {
  const errors: string[] = [];
  if (typeof request.taskId !== "string" || !/^[a-zA-Z0-9_-]{1,128}$/.test(request.taskId)) {
    errors.push("Invalid task ID.");
  }
  if (typeof request.language !== "string" || !ALLOWED_LANGUAGES.includes(request.language as SandboxLanguage)) {
    errors.push("Language is not allowed.");
  }
  if (typeof request.source !== "string" || !request.source.trim()) {
    errors.push("Source code is required.");
  } else if (new TextEncoder().encode(request.source).byteLength > MAX_SOURCE_BYTES) {
    errors.push("Source code exceeds the configured size limit.");
  }
  if (request.timeoutMs !== undefined &&
      (typeof request.timeoutMs !== "number" || !Number.isInteger(request.timeoutMs) ||
       request.timeoutMs < 100 || request.timeoutMs > MAX_TIMEOUT_MS)) {
    errors.push("Requested timeout is outside the permitted range.");
  }
  if (request.maxOutputBytes !== undefined &&
      (typeof request.maxOutputBytes !== "number" || !Number.isInteger(request.maxOutputBytes) ||
       request.maxOutputBytes < 1 || request.maxOutputBytes > MAX_OUTPUT_BYTES)) {
    errors.push("Requested output limit is outside the permitted range.");
  }
  return errors;
}
