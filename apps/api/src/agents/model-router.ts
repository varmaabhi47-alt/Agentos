import { DEFAULT_RUNTIME_POLICY, type ModelProvider, type ModelRequest, type ModelResponse, type RuntimePolicy } from './types';
import { evaluateModelUse } from './policy';

export class NoProviderAvailableError extends Error {
  constructor(message = 'No configured free model provider is currently available.') {
    super(message);
    this.name = 'NoProviderAvailableError';
  }
}

/**
 * Provider adapters are injected by the host application.
 * This router intentionally contains no API keys and no hard-coded provider assumptions.
 */
export class ModelRouter {
  constructor(
    private readonly providers: ModelProvider[],
    private readonly policy: RuntimePolicy = DEFAULT_RUNTIME_POLICY,
  ) {}

  async generate(request: ModelRequest): Promise<ModelResponse> {
    const failures: string[] = [];
    for (const provider of this.providers) {
      const policy = evaluateModelUse(provider, this.policy);
      if (!policy.allowed) {
        failures.push(`${provider.id}: ${policy.reason}`);
        continue;
      }
      let availability;
      try {
        availability = await provider.isAvailable();
      } catch {
        failures.push(`${provider.id}: availability check failed`);
        continue;
      }
      if (!availability.available) {
        failures.push(`${provider.id}: ${availability.reason || 'unavailable'}`);
        continue;
      }
      try {
        return await provider.generate(request);
      } catch {
        failures.push(`${provider.id}: generation failed`);
      }
    }
    throw new NoProviderAvailableError(failures.length ? failures.join('; ') : undefined);
  }
}

export function createUnconfiguredRouter(): ModelRouter {
  return new ModelRouter([]);
}