export type AgentId =
  | 'orchestrator'
  | 'research'
  | 'engineering'
  | 'science'
  | 'finance'
  | 'security'
  | 'aviation'
  | 'crypto-intelligence'
  | 'startup'
  | 'creative'
  | 'robotics';

export type TaskStatus = 'queued' | 'planning' | 'running' | 'waiting_approval' | 'completed' | 'failed' | 'cancelled';
export type RiskLevel = 'low' | 'medium' | 'high' | 'critical';

export interface AgentDefinition {
  id: AgentId;
  name: string;
  description: string;
  capabilities: string[];
  allowedTools: string[];
  externalActionsAllowed: false;
}

export interface TaskRequest {
  id: string;
  description: string;
  createdAt: string;
  status: TaskStatus;
}

export interface PlannedStep {
  id: string;
  agentId: Exclude<AgentId, 'orchestrator'>;
  objective: string;
  expectedOutput: string;
  risk: RiskLevel;
  requiresExternalAction: boolean;
}

export interface ExecutionPlan {
  taskId: string;
  summary: string;
  steps: PlannedStep[];
  createdAt: string;
  status: 'draft';
}

export interface ModelRequest {
  system: string;
  prompt: string;
  maxOutputTokens: number;
}

export interface ModelResponse {
  provider: string;
  model: string;
  text: string;
  inputTokens?: number;
  outputTokens?: number;
}

export interface ModelProvider {
  readonly id: string;
  readonly label: string;
  readonly paid: boolean;
  isAvailable(): Promise<{ available: boolean; reason?: string }>;
  generate(request: ModelRequest): Promise<ModelResponse>;
}

export interface RuntimePolicy {
  allowPaidModels: false;
  requireApprovalForExternalActions: true;
  allowExternalExecution: false;
  maxStepsPerPlan: number;
}

export const DEFAULT_RUNTIME_POLICY: RuntimePolicy = {
  allowPaidModels: false,
  requireApprovalForExternalActions: true,
  allowExternalExecution: false,
  maxStepsPerPlan: 12,
};