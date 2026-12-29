# ReputeAI architecture

The React console talks only to its same-origin FastAPI application. Production-style local serving uses the built dist directory. Vite proxies /v1 in development. A single FastAPI process hosts a PostgreSQL-backed polling worker. ReputeAI has no provider credentials, vector store or prompt pipeline.

```mermaid
flowchart LR
  UI[React] --> P[FastAPI]
  P --> DB[(reputeai)]
  DB --> W[Workflow worker]
  W -->|Review| L[ReviewLens API]
  L -->|Evidence and analysis| W
  W -->|Review and analysis| G[ReplyGuard API]
  G -->|Reply and checks| W
  W --> DB
  P -->|Workbook requests| L
  P -->|Workbook requests| G
```

## Ownership and identity

The server provisions one synthetic operator with explicit t1 membership in Cedar b1, s1 and s2. A local Argon2id hash verifies the password. A random opaque HttpOnly SameSite Strict cookie indexes an eight-hour in-memory session. The API checks the request origin and CSRF token on mutations. Login attempts are throttled. Restart requires sign-in. A changed membership invalidates the session. An authenticated actor cannot select a different tenant or override delegated headers. Platform reads, exports and worker claims filter on tenant, actor, brand and allowed stores. Agent API grants remain authoritative for downstream operations. Remove revoked platform grants separately, since cached platform history is readable during outages.

Business snapshots come from the intersection of both GET /stores results. Every common field including config_version must match. Both services must acknowledge the same profile again before dispatch. The platform pins taxonomy and policy versions independently. Common profile editing and review-content revisions are outside this demo. An identity collision returns conflict. Never change a review ID to bypass that conflict.

The workflow stores original review text, opaque IDs, versioned snapshots, workflow and agent references, trace and owner job IDs. RFC 8785 hashing uses the ten contract fields after normalizing optional fields and dates. ReviewLens evidence must slice the original Unicode code points exactly. The worker forwards the complete accepted Analysis as advice. ReplyGuard checks identity and evidence and selects overall sentiment for its prompt. It owns draft generation, retries, embedding comparisons, audit, approval checks and the sandbox receipt. ReputeAI does not claim attribute-by-attribute conditioning of the reply.

## Transactions and recovery

Commands are scoped by tenant, actor, path and idempotency key. A transaction advisory lock serializes matching keys. A changed body conflicts. Exact replay returns the current authorized workflow. A unique constraint protects each source and review within its tenant and store. The server persists the downstream key and payload before making the HTTP request. The worker locks one due row with FOR UPDATE SKIP LOCKED, performs a bounded operation and saves the next checkpoint. An interrupted transaction can replay the same downstream request key. Once a job ID is durable the worker polls that ID. Each step has an independent key. Accepted jobs retain the same trace. Agent cooldowns show the next scheduled attempt.

After three transient errors the workflow pauses. Explicit resume requires the latest version. A terminal retryable agent failure uses its job retry endpoint. A polling deadline can resume polling. There is no automatic replay of completed analysis or unapproved delivery. Timeouts, profile changes and failed validation leave earlier snapshots intact. Resolve stale or ambiguous states with the owning service before further action. The local worker is serial and holds a row lock during each HTTP operation. This trades throughput for simple crash recovery.

## Decisions and exports

The UI defaults to analyse and pauses before generation. Full and draft both request analysis first to keep the handoff grounded. All operations stop at human review or a hold. Only an explicit reasoned decision can approve a revision. Editing submits a new validation job. The agent verifies revision, role, history and policy. Only the approved checkpoint exposes separate confirmation for sandbox dispatch. The only supported mode is sandbox. A successful simulation still has Pending publishing status and no published time.

Exports use completed agent job IDs. A ZIP contains each available owner workbook without rewriting cells. An analysis-only export is available before a response exists. The latest completed revision job supplies the response workbook. The history and quality pages show operational snapshots, not accuracy evaluations. No automatic reconciliation of edits made directly in the separate consoles is provided.
