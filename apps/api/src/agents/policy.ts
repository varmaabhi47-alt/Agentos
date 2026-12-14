import { DEFAULT_RUNTIME_POLICY, type PlannedStep, type RuntimePolicy } from './types';

export interface PolicyDecision {
  allowed: boolean;
  reason: string;
  requiresApproval: boolean;
}

export function evaluateModelUse(
  provider: { id: string; paid: boolean },
  policy: RuntimePolicy = DEFAULT_RUNTIME_POLICY,
): PolicyDecision {
  if (provider.paid && !policy.allowPaidModels) {
    return { allowed: false, reason: 'Paid model usage is blocked by the zero-spend policy.', requiresApproval: false };
  }
  return { allowed: true, reason: 'Provider is permitted by the current model policy.', requiresApproval: false };
}

export function evaluateStep(
  step: PlannedStep,
  policy: RuntimePolicy = DEFAULT_RUNTIME_POLICY,
): PolicyDecision {
  if (step.requiresExternalAction && !policy.requireApprovalForExternalActions) {
    return { allowed: false, reason: 'Invalid policy configuration: external actions must require approval.', requiresApproval: true };
  }
  if (step.requiresExternalAction || step.risk === 'critical') {
    return {
      allowed: false,
      reason: step.requiresExternalAction
        ? 'External action is blocked until an exact, scoped approval flow and executor are implemented.'
        : 'Critical-risk work requires human review before execution.',
      requiresApproval: true,
    };
  }
  if (!policy.allowExternalExecution) {
    return { allowed: true, reason: 'Internal planning is allowed; external execution remains disabled.', requiresApproval: false };
  }
  return { allowed: true, reason: 'Internal step permitted.', requiresApproval: false };
}