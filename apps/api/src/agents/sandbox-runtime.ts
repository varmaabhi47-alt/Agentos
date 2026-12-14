import {
  DEFAULT_SANDBOX_POLICY,
  validateSandboxRequest,
  type SandboxExecutionRequest,
  type SandboxExecutionResult,
} from "./sandbox-policy";

export interface SandboxRuntime {
  execute(request: SandboxExecutionRequest): Promise<SandboxExecutionResult>;
  destroy(taskId: string): Promise<void>;
}

export class SandboxUnavailableError extends Error {
  constructor(message = "No isolated sandbox runtime is configured.") {
    super(message);
    this.name = "SandboxUnavailableError";
  }
}

/** Default runtime deliberately fails closed. */
export class UnconfiguredSandboxRuntime implements SandboxRuntime {
  async execute(_request: SandboxExecutionRequest): Promise<SandboxExecutionResult> {
    throw new SandboxUnavailableError();
  }

  async destroy(_taskId: string): Promise<void> {
    // No sandbox was created; nothing to destroy.
  }
}

/**
 * Server-to-server adapter for the separately deployed sandbox Worker.
 * The token is sent only in the Worker-to-Worker Authorization header; it is
 * never included in the execution payload or injected into the container.
 */
export class RemoteSandboxRuntime implements SandboxRuntime {
  constructor(
    private readonly endpoint: string | undefined,
    private readonly token: string | undefined,
    private readonly enabled: boolean,
  ) {}

  async execute(request: SandboxExecutionRequest): Promise<SandboxExecutionResult> {
    if (!this.enabled || !this.endpoint || !this.token) {
      throw new SandboxUnavailableError("Remote sandbox is not explicitly enabled or configured.");
    }

    const policy = { ...DEFAULT_SANDBOX_POLICY, enabled: true };
    const errors = validateSandboxRequest(request, policy);
    if (errors.length) throw new Error(`Sandbox policy rejected the request: ${errors.join(" ")}`);

    let url: URL;
    try {
      url = new URL(this.endpoint);
    } catch {
      throw new SandboxUnavailableError("Remote sandbox URL is invalid.");
    }
    if (url.protocol !== "https:" || url.username || url.password) {
      throw new SandboxUnavailableError("Remote sandbox must use HTTPS and cannot include URL credentials.");
    }

    const response = await fetch(new URL("/internal/execute", url), {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${this.token}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(request),
      signal: AbortSignal.timeout(60_000),
    });

    const payload = await response.json() as Record<string, unknown>;
    if (!response.ok) {
      const message = typeof payload.error === "string" ? payload.error : "Remote sandbox execution failed.";
      throw new Error(`Remote sandbox HTTP ${response.status}: ${message}`);
    }
    if (typeof payload.stdout !== "string" || typeof payload.stderr !== "string" ||
        typeof payload.exitCode !== "number") {
      throw new Error("Remote sandbox returned an invalid execution result.");
    }

    return {
      stdout: payload.stdout,
      stderr: payload.stderr,
      exitCode: payload.exitCode,
      durationMs: typeof payload.durationMs === "number" ? payload.durationMs : 0,
      truncated: payload.truncated === true,
      timedOut: payload.timedOut === true,
    };
  }

  async destroy(_taskId: string): Promise<void> {
    // Each remote execution uses a one-shot container and destroys it in finally.
  }
}
