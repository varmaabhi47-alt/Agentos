# Agent runtime milestone

## Added

- Typed specialist-agent registry.
- Read-only `GET /api/agents` catalog endpoint. It reports configured role definitions, not running agents.
- Provider-neutral model router with hard rejection of paid providers under the default policy.
- Draft task planner that routes by task keywords to relevant specialist roles.
- Plan validation and explicit prohibition on external-action steps.
- D1-backed scoped memory repository using bounded keyword matching.
- Database migration for persistent memories.
- CI workflow for dashboard build and Worker API type-check.

## Not yet active

These modules are foundations, not a running autonomous service. There are no provider adapters, no model credentials, no background task consumer, no sandbox execution service, no web-search connector, and no external-action executor connected yet.

The planner currently performs transparent keyword routing. It does not claim to understand a task using an LLM. The model router fails closed when no configured free provider is available. The agent catalog lists available role definitions; it does not indicate that agents are online or executing.

## Next requirements before autonomy

1. Implement and test real provider adapters against current free-tier terms.
2. Add secure user sessions; do not expose privileged Worker tokens in the browser.
3. Add task claiming with leases, retries, idempotency, and cancellation.
4. Add isolated sandbox execution with strict resource and network controls.
5. Add approval records bound to a canonical action payload, expiry, user identity, and one-time nonce.
6. Add append-only audit writes for planning, tool use, approvals, and results.
7. Add monitoring, quotas, and a global pause switch.
8. Test prompt-injection and secret-exfiltration defenses.

No deployment is performed by this milestone.
## Task planning API

When an authenticated client submits a task, the Worker now creates a deterministic draft plan using the specialist registry, validates its steps, and stores the plan JSON alongside the queued task. The create response includes the draft plan and explicitly states that no execution occurred. Authenticated task listing includes the parsed draft plan.

The planner is currently keyword-based, not LLM-based. Apply migration `0003_task_plans.sql` before using task creation against a deployed D1 database. The browser remains read-only until user authentication is implemented.
