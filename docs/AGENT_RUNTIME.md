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

These modules are foundations, not a running autonomous service. There are provider adapter foundations but no configured model credentials or background task consumer, no sandbox execution service, no web-search connector, and no external-action executor connected yet.

The planner currently performs transparent keyword routing. It does not claim to understand a task using an LLM. The model router fails closed when no configured free provider is available. The agent catalog lists available role definitions; it does not indicate that agents are online or executing.

## Next requirements before autonomy

1. Add provider adapter integration tests and verify live free-tier terms/quotas before enabling keys.
2. Add secure user sessions; do not expose privileged Worker tokens in the browser.
3. Build a scheduled/background task consumer with idempotent execution and lease-aware cancellation.
4. Add isolated sandbox execution with strict resource and network controls.
5. Add approval records bound to a canonical action payload, expiry, user identity, and one-time nonce.
6. Add append-only audit writes for planning, tool use, approvals, and results; task lifecycle events now have their own table.
7. Add metrics, quota enforcement, and alerting; a server-side task-claim pause switch now exists.
8. Test prompt-injection and secret-exfiltration defenses.

No deployment is performed by this milestone.
## Task planning API

When an authenticated client submits a task, the Worker now creates a deterministic draft plan using the specialist registry, validates its steps, and stores the plan JSON alongside the queued task. The create response includes the draft plan and explicitly states that no execution occurred. Authenticated task listing includes the parsed draft plan.

The planner is currently keyword-based, not LLM-based. Apply migration `0003_task_plans.sql` before using task creation against a deployed D1 database. The browser remains read-only until user authentication is implemented.


## Opt-in provider adapters

Server-only adapters now exist for Gemini and Groq. They are not invoked automatically and no inference endpoint is exposed yet. A provider is included only when its API key and exact acknowledgement flag are both present:

- Gemini: set Worker secrets `GEMINI_API_KEY` and `GEMINI_FREE_TIER_ACK=I_ACCEPT_FREE_TIER_DATA_TERMS`. The only allowed model ID is `gemini-2.5-flash`.
- Groq: set Worker secrets `GROQ_API_KEY` and `GROQ_ZERO_BILLING_ACK=I_CONFIRMED_BILLING_DISABLED`. The only allowed model ID is `llama-3.3-70b-versatile`.

The read-only `GET /api/providers` endpoint reports whether each provider is configured and whether its model passes the allowlist. It does not call either provider. Keys must be stored as Worker secrets and never in dashboard/browser configuration.

Important: a free-tier acknowledgement is an operator safeguard, not a guarantee against provider billing. Confirm billing is disabled in the provider account before configuring a key. Free-tier availability, quotas, model IDs, and terms can change. Gemini free-tier prompts may be used to improve Google products; do not send confidential or sensitive data. Adapters retry a 429 once using the provider's Retry-After header when available, then fail closed.

No provider keys have been configured by this commit. No inference has been run, no task worker has been activated, and no deployment has been performed.


## Durable task queue foundation

Migration `0004_task_execution.sql` adds bounded retry metadata, task leases, cancellation flags, and a task event history. The authenticated Worker API now supports:

- `POST /api/internal/tasks/claim`: atomically leases one eligible queued task for up to five minutes.
- `POST /api/internal/tasks/:id/heartbeat`: extends a valid lease.
- `POST /api/internal/tasks/:id/complete`: records completion only when the lease token matches.
- `POST /api/internal/tasks/:id/fail`: records failure and schedules bounded exponential retries (maximum three attempts by default).
- `POST /api/tasks/:id/cancel`: cancels queued work immediately or flags running work for cooperative cancellation.

Internal queue routes require the server bearer token. Worker lifecycle calls also require the task-specific lease token in `X-AgentOS-Lease-Token`. A stale worker cannot complete or fail a task after losing its lease. Expired leases are recovered on the next claim request; cancelled work is not retried. Task creation, claims, retries, cancellation, and completion are recorded in `task_events`.

This is a queue coordination API, not a background worker. No scheduled consumer calls the claim endpoint yet, and the API does not execute plans, invoke model providers, run generated code, or perform external actions. A task marked completed at this stage means only that a trusted internal worker reported completion; there is not yet a real agent execution engine. Apply migrations `0001_initial.sql` through `0004_task_execution.sql` in order before using these endpoints against D1.


## Global pause control

Set the Worker variable `AGENTOS_PAUSED=true` to prevent the internal claim endpoint from leasing new work. `GET /api/status` reports the pause state. Remove the variable or set it to `false` to allow claims again. This does not terminate an already-running worker; workers must continue checking cancellation and lease heartbeats. The pause switch is server-side and does not create an external-action executor.


## Guarded scheduled task worker

A Cloudflare scheduled handler now checks for work once per minute. It is inert unless the server-side Worker variable `AGENTOS_WORKER_ENABLED=true` is explicitly set, and it also stops claiming tasks when `AGENTOS_PAUSED=true`. It checks that at least one explicitly acknowledged, allowlisted provider is configured before leasing a task, so an unconfigured system does not burn attempts.

For a claimed task, the worker sends only the task description to the selected provider; it does not retrieve or transmit stored memories. The model is instructed that it has no tools, internet, shell, or external-action capability. Its draft output is stored in `task_results` and included in authenticated task-list responses. Provider errors enter the existing bounded retry/failure path. A task result is a model-generated draft, not a verified answer or an executed plan.

New migration: apply `0005_task_results.sql` after migrations `0001`–`0004`.

### Worker activation safeguards

- The scheduled trigger is configured, but the worker remains disabled by default.
- Do not set `AGENTOS_WORKER_ENABLED=true` until provider billing/privacy settings are checked and the required migrations are applied.
- Gemini free-tier prompts may be used to improve Google products; do not send confidential or sensitive content.
- Provider free-tier limits and terms can change; zero billing is not guaranteed by this code.
- No internet search, code execution, filesystem access, or external action tools are connected.
- External actions remain prohibited in the runtime. Any future external-action executor must create a canonical approval request and wait for explicit user approval.
- No Cloudflare deployment, D1 migration, provider key configuration, or worker activation was performed by this commit.


## Isolated code-execution sandbox foundation

AgentOS now has a sandbox policy contract and runtime adapter boundary:

- Allowed language identifiers are JavaScript and Python.
- Source size is capped at 32 KB.
- Per-job timeout is capped at 15 seconds.
- Captured output is capped at 20 KB.
- Network access, secret injection, and external actions are prohibited by policy.
- The default policy is disabled.
- The default runtime fails closed; it does not execute code in the API Worker.

**Important platform/cost constraint (checked 14 Dec 2026):** Cloudflare's container-backed Sandbox service is documented as available on the Workers Paid plan. Cloudflare's published Workers Paid minimum is USD $5/month. Cloudflare Dynamic Workers, an alternative for isolated JavaScript execution, are also documented as Workers Paid-only. Therefore neither option satisfies AgentOS's ₹0/month requirement. Sources: [Sandbox overview](https://developers.cloudflare.com/sandbox/) and [Workers pricing](https://developers.cloudflare.com/workers/platform/pricing/).

The next implementation step is a real container-backed adapter, with a dedicated sandbox Worker/container, strict egress denial, per-task ephemeral workspace, no application secrets, bounded execution and output, and destruction/cleanup. It must remain disabled until a compatible plan is explicitly approved. We will not substitute `eval`, `node:vm`, or local Miniflare for a security boundary. Cloudflare explicitly warns that Miniflare is not hardened for running untrusted code.

No sandbox container has been created, no paid plan has been enabled, and no code has been executed by this foundation.
