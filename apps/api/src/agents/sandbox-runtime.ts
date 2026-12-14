import type { SandboxExecutionRequest, SandboxExecutionResult } from './sandbox-policy';

/**
 * Adapter boundary for a separately isolated execution service.
 * Never implement this by using eval(), Function(), node:vm, or Miniflare
 * to execute untrusted code inside the AgentOS API Worker.
 */
export interface SandboxRuntime {
  execute(request: SandboxExecutionRequest): Promise<SandboxExecutionResult>;
  destroy(taskId: string): Promise<void>;
}

export class SandboxUnavailableError extends Error {
  constructor(message = 'No isolated sandbox runtime is configured.') {
    super(message);
    this.name = 'SandboxUnavailableError';
  }
}

/**
 * Default runtime deliberately fails closed. A real container-backed adapter
 * must be configured before AgentOS can execute generated or user-supplied code.
 */
export class UnconfiguredSandboxRuntime implements SandboxRuntime {
  async execute(_request: SandboxExecutionRequest): Promise<SandboxExecutionResult> {
    throw new SandboxUnavailableError();
  }

  async destroy(_taskId: string): Promise<void> {
    // No sandbox was created; nothing to destroy.
  }
}
