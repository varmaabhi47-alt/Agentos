import { AGENTS } from './registry';
import { DEFAULT_RUNTIME_POLICY, type ExecutionPlan, type PlannedStep, type TaskRequest } from './types';

const ROUTES: Array<{ agentId: PlannedStep['agentId']; terms: string[]; objective: string; output: string }> = [
  { agentId: 'research', terms: ['research', 'compare', 'find sources', 'investigate', 'latest'], objective: 'Gather and evaluate relevant evidence.', output: 'A source-backed research brief.' },
  { agentId: 'engineering', terms: ['build', 'code', 'develop', 'debug', 'software', 'app', 'sandbox'], objective: 'Design and implement the requested software change in an isolated sandbox.', output: 'A tested code change and implementation notes.' },
  { agentId: 'science', terms: ['scientific', 'paper', 'study', 'experiment', 'hypothesis'], objective: 'Review scientific evidence and methods.', output: 'A reproducible scientific analysis.' },
  { agentId: 'finance', terms: ['stock', 'investment', 'valuation', 'financial', 'portfolio'], objective: 'Analyze financial information and risks without placing trades.', output: 'A sourced financial analysis.' },
  { agentId: 'security', terms: ['security', 'audit', 'vulnerability', 'threat', 'secure'], objective: 'Review defensive security risks and mitigations.', output: 'A defensive security assessment.' },
  { agentId: 'aviation', terms: ['pilot', 'aviation', 'flight', 'aircraft', 'navigation'], objective: 'Research aviation information using authoritative references.', output: 'An aviation study or reference brief.' },
  { agentId: 'crypto-intelligence', terms: ['crypto', 'token', 'solana', 'blockchain', 'wallet'], objective: 'Analyze public blockchain and market data without signing or submitting transactions.', output: 'A crypto intelligence report.' },
  { agentId: 'startup', terms: ['startup', 'business', 'market size', 'customers', 'competitors'], objective: 'Assess customers, competitors, market structure, and business model.', output: 'A startup opportunity brief.' },
  { agentId: 'robotics', terms: ['robot', 'robotics', 'drone', 'vtol', 'hardware'], objective: 'Develop a simulation-first robotics systems plan.', output: 'A robotics design and test plan.' },
];

export function createDraftPlan(task: TaskRequest): ExecutionPlan {
  const normalized = task.description.toLowerCase();
  const matched = ROUTES.filter((route) => route.terms.some((term) => normalized.includes(term)));
  const selected = (matched.length ? matched : [
    { agentId: 'research' as const, objective: 'Clarify the task and gather relevant evidence.', output: 'A concise task brief with sources and assumptions.' },
  ]).slice(0, DEFAULT_RUNTIME_POLICY.maxStepsPerPlan);

  const steps: PlannedStep[] = selected.map((route, index) => ({
    id: `${task.id}-step-${index + 1}`,
    agentId: route.agentId,
    objective: route.objective,
    expectedOutput: route.output,
    risk: 'medium',
    requiresExternalAction: false,
  }));

  return {
    taskId: task.id,
    summary: `Draft plan for: ${task.description}`,
    steps,
    createdAt: new Date().toISOString(),
    status: 'draft',
  };
}

export function validateDraftPlan(plan: ExecutionPlan): string[] {
  const errors: string[] = [];
  if (!plan.steps.length) errors.push('A plan must contain at least one step.');
  if (plan.steps.length > DEFAULT_RUNTIME_POLICY.maxStepsPerPlan) errors.push('Plan exceeds the configured step limit.');
  for (const step of plan.steps) {
    if (!AGENTS[step.agentId]) errors.push(`Unknown agent: ${step.agentId}`);
    if (step.requiresExternalAction) errors.push(`Step ${step.id} proposes an external action and cannot execute automatically.`);
  }
  return errors;
}