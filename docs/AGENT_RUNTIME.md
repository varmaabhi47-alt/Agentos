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

For ordinary tasks, the worker sends only the task description to the selected provider; it does not retrieve or transmit stored memories. The model has no tools, internet, shell, or external-action capability, and its draft output is stored in `task_results`. The explicit `sandbox:` code-task path uses a separate code-generation prompt and, only when the sandbox is enabled and configured, sends the generated source to the isolated no-network container. No external-action tools are available in either path. Provider and sandbox errors enter the existing bounded retry/failure path. Model-generated drafts and code are untrusted outputs, not verified answers or executed external actions.

New migration: apply `0005_task_results.sql` after migrations `0001`–`0004`.

### Worker activation safeguards

- The scheduled trigger is configured, but the worker remains disabled by default.
- Do not set `AGENTOS_WORKER_ENABLED=true` until provider billing/privacy settings are checked and the required migrations are applied.
- Gemini free-tier prompts may be used to improve Google products; do not send confidential or sensitive content.
- Provider free-tier limits and terms can change; zero billing is not guaranteed by this code.
- No internet search, code execution, filesystem access, or external action tools are connected.
- External actions remain prohibited in the runtime. Any future external-action executor must create a canonical approval request and wait for explicit user approval.
- No Cloudflare deployment, D1 migration, provider key configuration, or worker activation was performed by this commit.


## Isolated code-execution sandbox

The repository now contains a separate sandbox Worker under `apps/sandbox`, isolated from the dashboard/API Worker:

- Uses Cloudflare Sandbox SDK 1.0 preview (`@cloudflare/sandbox@next`) and a matching `cloudflare/sandbox:next-python` container image.
- Dedicated Worker and Durable Object binding; it is not merged into the main API Worker.
- Internal endpoint: `POST /internal/execute`, protected by a separate `SANDBOX_API_TOKEN`.
- API-to-sandbox adapter: `POST /api/internal/sandbox/execute`, protected by the existing server bearer token.
- Sandbox activation is disabled by default. Both Workers require explicit server-side configuration before execution can occur.
- Supported runtimes: Python and JavaScript. Each run uses argv (no shell interpolation), a one-shot sandbox ID, and destroys the container in a `finally` block.
- Limits: 128 KB JSON request ceiling, 32 KB UTF-8 source ceiling, 15-second remote process deadline, 20 KB combined captured output ceiling.
- No credentials or application environment variables are passed into the container. The API token is used only for Worker-to-Worker authentication and is not included in the execution payload.
- Outbound Internet access is disabled by default for Cloudflare Sandboxes. No outbound allowlist or outbound handler is configured.
- The sandbox cannot invoke AgentOS external-action tools. Its output is untrusted and must be treated as data.

The main API Worker now has a server-authenticated internal route and a remote adapter. A task whose description begins with `sandbox:` is sent through a dedicated code-generation prompt that must return a strict JSON `{language, source}` payload. The worker checks cancellation before execution, validates the generated source, and invokes the isolated sandbox only when `AGENTOS_SANDBOX_ENABLED=true` and the endpoint/token are configured. It records `task.sandbox_started` and `task.sandbox_finished` metadata without storing source code in event details. Otherwise it returns the generated code as a draft marked **Not run**. Ordinary tasks never invoke the sandbox. The default API-side sandbox policy remains disabled.

### Cost and activation gate

Cloudflare documents container-backed Sandboxes as available on the Workers Paid plan. The account minimum is USD $5/month. The included monthly Containers allowance is 25 GiB-hours of memory, 375 vCPU-minutes, and 200 GB-hours of disk; usage above those allowances is billed separately. The Free plan lists no Containers allowance. This conflicts with the project's ₹0/month requirement. Therefore:

- No Cloudflare Paid plan has been enabled or purchased.
- No sandbox Worker has been deployed.
- No container image has been built or started in Cloudflare.
- No sandbox secrets or endpoint URLs have been configured.
- `SANDBOX_ENABLED` remains `false` in the committed Wrangler configuration.
- No untrusted code has been executed.

The code and CI type-check are a deploy-ready foundation, not evidence of a running sandbox. Do not deploy, enable, or incur charges without the user's explicit approval. Do not replace container isolation with `eval`, `Function`, `node:vm`, or Miniflare.

