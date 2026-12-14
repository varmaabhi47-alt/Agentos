import type { AgentDefinition, AgentId } from './types';

export const AGENTS: Record<AgentId, AgentDefinition> = {
  orchestrator: {
    id: 'orchestrator',
    name: 'CEO Orchestrator',
    description: 'Breaks goals into bounded work and coordinates specialist agents.',
    capabilities: ['task decomposition', 'routing', 'progress coordination'],
    allowedTools: ['internal-task-planning'],
    externalActionsAllowed: false,
  },
  research: {
    id: 'research',
    name: 'Research Agent',
    description: 'Collects evidence, compares sources, and writes cited research briefs.',
    capabilities: ['web research', 'source evaluation', 'literature review'],
    allowedTools: ['approved-read-only-research'],
    externalActionsAllowed: false,
  },
  engineering: {
    id: 'engineering',
    name: 'Software Engineer',
    description: 'Designs code changes, writes tests, and reviews implementation in a sandbox.',
    capabilities: ['software design', 'coding', 'testing', 'code review'],
    allowedTools: ['isolated-code-sandbox'],
    externalActionsAllowed: false,
  },
  science: {
    id: 'science',
    name: 'Science Agent',
    description: 'Reviews scientific literature and produces reproducible analysis.',
    capabilities: ['paper review', 'data analysis', 'methodology'],
    allowedTools: ['approved-read-only-research', 'isolated-code-sandbox'],
    externalActionsAllowed: false,
  },
  finance: {
    id: 'finance',
    name: 'Finance Agent',
    description: 'Performs financial research and calculations; it cannot place trades.',
    capabilities: ['financial research', 'valuation', 'risk analysis'],
    allowedTools: ['approved-read-only-finance-data'],
    externalActionsAllowed: false,
  },
  security: {
    id: 'security',
    name: 'Cybersecurity Agent',
    description: 'Performs defensive threat modeling, secure design review, and code auditing.',
    capabilities: ['threat modeling', 'defensive security', 'secure code review'],
    allowedTools: ['isolated-code-sandbox'],
    externalActionsAllowed: false,
  },
  aviation: {
    id: 'aviation',
    name: 'Aviation Agent',
    description: 'Supports aviation study, flight planning education, and source-backed reference research.',
    capabilities: ['aviation research', 'navigation theory', 'study support'],
    allowedTools: ['approved-read-only-research'],
    externalActionsAllowed: false,
  },
  'crypto-intelligence': {
    id: 'crypto-intelligence',
    name: 'Crypto Intelligence Agent',
    description: 'Analyzes public blockchain data and market structure; it cannot trade or sign transactions.',
    capabilities: ['on-chain research', 'token risk analysis', 'market monitoring'],
    allowedTools: ['approved-read-only-chain-data'],
    externalActionsAllowed: false,
  },
  startup: {
    id: 'startup',
    name: 'Startup Agent',
    description: 'Researches markets, customers, competitors, and business models.',
    capabilities: ['market research', 'customer discovery', 'business planning'],
    allowedTools: ['approved-read-only-research'],
    externalActionsAllowed: false,
  },
  creative: {
    id: 'creative',
    name: 'Creative Agent',
    description: 'Develops concepts, content drafts, and creative briefs.',
    capabilities: ['ideation', 'writing', 'creative direction'],
    allowedTools: ['internal-drafting'],
    externalActionsAllowed: false,
  },
  robotics: {
    id: 'robotics',
    name: 'Robotics Agent',
    description: 'Researches robotics systems and develops simulation-first engineering plans.',
    capabilities: ['robotics research', 'simulation planning', 'systems design'],
    allowedTools: ['approved-read-only-research', 'isolated-code-sandbox'],
    externalActionsAllowed: false,
  },
};

export function listAgents(): AgentDefinition[] {
  return Object.values(AGENTS);
}

export function getAgent(id: AgentId): AgentDefinition {
  return AGENTS[id];
}