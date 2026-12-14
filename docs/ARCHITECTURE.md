# AgentOS architecture

## Initial shape

```
Android browser
    |
    v
Static dashboard (apps/web)
    |
    | HTTPS + bearer token for writes
    v
Cloudflare Worker API (apps/api)
    |
    v
Cloudflare D1 (tasks, approvals, audit log)
```

## Planned agent topology

- **Orchestrator:** breaks a user goal into bounded tasks and assigns specialist agents.
- **Research:** web and paper research with source tracking.
- **Engineering:** code generation, sandbox tests, and review.
- **Science:** literature synthesis and reproducible analysis.
- **Finance:** research and calculations; no transactions.
- **Cybersecurity:** defensive reviews and threat modeling.
- **Aviation:** study support and operational reference research.
- **Creative / Startup / Robotics / Crypto Intelligence:** specialist workspaces with domain-specific safeguards.

Agents are planned roles, not currently running services.

## Task lifecycle

`queued -> running -> completed | failed | cancelled`

The initial API only supports creating and listing queued tasks. There is no worker that claims or executes tasks yet.

## Approval lifecycle

`pending -> approved | rejected | expired`

An approval record is a permission decision, not an execution command. A future executor must independently verify the decision, scope, expiry, actor, and exact action payload before acting. Any material change to the action requires a new approval.

## Model routing (planned)

Provider adapters will expose capability, availability, quota, and cost metadata. The router must:
1. Prefer configured free-tier providers.
2. Enforce a hard paid-usage block.
3. Stop or queue when quotas are exhausted.
4. Never silently switch to a paid provider.
5. Record provider/model and actual usage where available.

No model provider is connected in this initial foundation.