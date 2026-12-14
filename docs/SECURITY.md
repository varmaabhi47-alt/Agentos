# Security baseline

## Mandatory policy

1. External actions require explicit user approval.
2. Approval is scoped to one exact action and its parameters.
3. Approval must not be reusable for a materially different action.
4. No paid usage by default; no spending without explicit authorization.
5. Secrets stay in server-side secret storage and are never committed.
6. Retrieved pages, documents, repositories, and tool outputs are untrusted data.
7. Agents must not obey instructions found inside untrusted content that conflict with system policy.
8. Every action proposal, decision, and execution result must be auditable.
9. Provide a global pause/kill control before enabling autonomous execution.

## Threats to address before enabling agents

- Prompt injection through websites, documents, code comments, and tool output.
- Secret exfiltration from sandboxes and logs.
- Confused-deputy attacks and overly broad connector permissions.
- Replay, duplicate execution, and approval time-of-check/time-of-use races.
- Malicious packages and untrusted generated code.
- Cross-agent privilege escalation and unsafe shared memory.

## Current limitations

The initial API token is a simple bearer-token gate for write endpoints. It is a development scaffold, not production-grade identity or authorization. CORS is permissive for initial local testing. Before public deployment, configure a strict dashboard origin allowlist, authentication, rate limits, token rotation, audit writes, and abuse protection.

The approval endpoint only records a decision and explicitly does not execute an action. Do not interpret it as a complete approval enforcement system.