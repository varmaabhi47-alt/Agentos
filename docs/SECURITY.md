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

## Current API protections

- Task and approval read/write endpoints require the server-side bearer token.
- Public status and agent-catalog endpoints expose no task or memory content.
- Cross-origin browser access is enabled only when the request origin exactly matches the configured `DASHBOARD_ORIGIN`.
- The browser app must never receive the privileged Worker token. A proper user-session/authentication layer is required before dashboard access to private task data is enabled.

## Threats to address before enabling agents

- Prompt injection through websites, documents, code comments, and tool output.
- Secret exfiltration from sandboxes and logs.
- Confused-deputy attacks and overly broad connector permissions.
- Replay, duplicate execution, and approval time-of-check/time-of-use races.
- Malicious packages and untrusted generated code.
- Cross-agent privilege escalation and unsafe shared memory.

## Current limitations

The initial API token is a simple bearer-token gate for private endpoints. It is a development scaffold, not production-grade identity or authorization. Before public deployment, configure a strict dashboard origin allowlist, user authentication, rate limits, token rotation, append-only audit writes, and abuse protection.

The approval endpoint only records a decision and explicitly does not execute an action. Do not interpret it as a complete approval enforcement system. No autonomous agent executor is enabled.