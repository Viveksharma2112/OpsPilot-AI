# OpsPilot AI architecture — Phase 6 (PostgreSQL and real-time monitoring; 0.6.0)

The modular monorepo combines FastAPI, LangGraph, LangChain Gemini/mock providers, local Chroma retrieval, optional PostgreSQL relational persistence and checkpoints, legacy SQLite episodic memory, actual MCP stdio tools, SSE, and React/Tailwind. Remediation remains an allowlisted in-memory simulator. Existing agents and all 11 tools are preserved.

## Workflow

```mermaid
flowchart TD
    UI[React: provider, knowledge, workflow and tool panels] --> API[FastAPI /api/v1]
    API --> S[Incident service: transitions and usage]
    S --> Supervisor
    Supervisor -->|initial| Monitoring
    Monitoring --> Retrieval[Knowledge Retrieval Agent]
    Monitoring --> Broker[MCP client: signed bounded context]
    Retrieval --> Broker
    Broker -->|actual stdio| MCP[Local MCP server: 11 typed tools]
    MCP --> Chroma[Local Chroma runbooks and MiniLM vectors]
    MCP --> Episodes[SQLite verified simulation episodes]
    Retrieval --> Diagnosis
    Diagnosis --> Planning
    Planning --> Approval[LangGraph interrupt: approve exact plan version]
    Approval -->|approved| Execution[Execution agent]
    Execution --> Broker
    MCP --> Ledger[SQLite incident/plan reservation]
    Ledger --> Simulator[Allowlisted in-memory simulator]
    Approval -->|rejected| Reporting
    Execution --> Verification[Deterministic metric check and provider reflection]
    Verification --> Supervisor
    Supervisor -->|failed; attempts remain| Planning
    Supervisor -->|resolved or exhausted| Reporting
    Reporting --> Result[Terminal result]
    Result -->|verified simulated resolution only| Episodes
```

## Responsibilities

| Module | Responsibility |
| --- | --- |
| [api/](../backend/app/api/) | Health, incident, runtime, and knowledge contracts |
| [schemas/incident.py](../backend/app/schemas/incident.py) | Typed shared working state and requests |
| [schemas/reasoning.py](../backend/app/schemas/reasoning.py) | Bounded structured reasoning and two-step plan outputs |
| [core/config.py](../backend/app/core/config.py) | Root environment, explicit provider/model, secret field, bounded settings |
| [core/safety.py](../backend/app/core/safety.py) | Credential-pattern rejection and known-key redaction |
| [services/incidents.py](../backend/app/services/incidents.py) | Lifecycle, lock, graph invocation, usage aggregation, sanitized failures |
| [services/knowledge.py](../backend/app/services/knowledge.py) | Lazy persistent Chroma, chunking, metadata filters, ingestion/query/delete |
| [repositories/incidents.py](../backend/app/repositories/incidents.py) | Process-local incident snapshots |
| [repositories/memory.py](../backend/app/repositories/memory.py) | SQLite verified episodic facts and same-scenario retrieval |
| [workflows/incident.py](../backend/app/workflows/incident.py) | Graph routing, checkpointer, approval interrupt |
| [agents/](../backend/app/agents/) | Supervisor, Monitoring, Knowledge Retrieval, Diagnosis, Planning, Execution, Verification, Reporting |
| [integrations/gemini.py](../backend/app/integrations/gemini.py) | LangChain structured-output Gemini adapter |
| [integrations/providers.py](../backend/app/integrations/providers.py) | Provider protocol and deterministic mock implementation |
| [integrations/embeddings.py](../backend/app/integrations/embeddings.py) | CPU ONNX MiniLM with workspace-local cache |
| [integrations/simulator.py](../backend/app/integrations/simulator.py) | Numeric fixtures, recovery thresholds, plan validation, simulation |
| [integrations/mcp_contract.py](../backend/app/integrations/mcp_contract.py) | Eleven-tool allowlist, strict typed contracts and HMAC signatures |
| [integrations/mcp_client.py](../backend/app/integrations/mcp_client.py) | Official SDK stdio sessions, discovery, signed context, bounded calls and sanitized history |
| [integrations/mcp_server.py](../backend/app/integrations/mcp_server.py) | Local FastMCP tools, server-side validation, persistent duplicate reservation and simulation |
| [api/tools.py](../backend/app/api/tools.py) | Discovery and optionally incident-filtered tool history; no arbitrary execution endpoint |
| [data/runbooks/](../data/runbooks/) | Five authored troubleshooting references |
| [frontend/src/components/](../frontend/src/components/) | Provider/knowledge panel and workflow evidence/history UI |

Health remains independent of workflow execution, retrieval, model downloads, and provider requests. Services and embedding clients initialize lazily; the existing root virtual environment is retained.

## Provider contract and structured reasoning

`ReasoningProvider.reason(operation, state)` supports diagnosis, planning, reflection, and reporting. The mock provider returns deterministic rules through the existing LangChain runnable-backed methods. The Gemini implementation uses `ChatGoogleGenerativeAI.with_structured_output(..., method="json_schema", include_raw=True)`.

Structured results contain bounded summary, evidence, and source IDs; plans additionally contain exactly two bounded action objects. The adapter validates output with Pydantic, rejects unknown or missing citations when context exists, and redacts known keys/credential patterns before returning content to graph state. It never silently falls back to mock behavior.

Context includes simulated observations, prior diagnosis/plan/verification/reflection, retrieved chunks, and safe episode facts. User titles, approval comments, API keys, and environment files are not sent as reasoning context. Retrieved text is explicitly untrusted data, not system instructions. Gemini can select one or two distinct read-only diagnostic tools using `bind_tools`; only empty model arguments are accepted. Search grounding, shell execution, model-directed remediation, and billing APIs are not enabled.

Default mode is `deterministic_mock`. Gemini requires explicit configuration and a key, with a currently allowlisted `gemini-3.5-flash-lite` model. Missing keys fail at reasoning time so health can still work. LangSmith tracing is disabled.

Each Gemini attempt has a 1–30 second timeout; additional retries are bounded to 0–2. Rate limits/access failures/invalid outputs are not retried; transient errors use a short capped delay. A process-local request-attempt budget defaults to 50. This is a development usage control, not proof of free billing. No paid model substitution exists.

Token usage is reported per incident and cumulatively per process. Failed/absent usage data increments an unknown-usage counter. Service invocation deltas preserve usage across approval resumes and provider failures without counting unrelated incident requests.

## RAG and semantic memory

The production embedding is free `all-MiniLM-L6-v2` via ONNX Runtime on CPU. Chroma's bundled adapter downloads the model into `.data/models/minilm` on first embedding use and checks its bundled hash. Thereafter embedding runs locally. Collections receive explicit embeddings; no default remote embedding provider is used.

Documents are limited to 20,000 characters, chunked at 900 characters with 150-character overlap. Chunk IDs combine a validated document ID, chunk index, and content digest. Metadata includes title, scenario, chunk index, and an untrusted-reference marker. Upserts replace changed chunks and delete obsolete IDs. A model identity check prevents reusing a collection with a different embedding model.

Chroma cosine queries return up to five nearest chunks, optionally filtered by scenario; the retrieval agent uses three. References include stable chunk IDs, excerpts, metadata, and distances. Empty stores yield no references. The UI can seed, list, ingest, search, and delete runbooks. No automatic promotion of generated answers into runbooks exists.

Credential-like content and exact known keys are rejected at ingestion/query boundaries. Validation responses omit submitted values. These checks reduce exposure but cannot guarantee detection of arbitrary secrets or prevent all prompt injection; non-executable tool boundaries and action validation remain authoritative.

## Three memory layers

1. **Working memory:** typed LangGraph state holds observations, diagnosis/evidence, retrieved sources, episode references, plans/versions, attempts, reflection, report, history, and provider labels. API snapshots add per-incident usage totals. Graph checkpoints and active incidents are process-local in memory mode and durable in opt-in PostgreSQL mode.
2. **Semantic memory:** persisted Chroma runbook chunks and local embeddings support similarity search. All text remains reference data.
3. **Episodic memory:** SQLite stores only verified simulated resolutions. Eligibility requires terminal resolved status, deterministic passing metrics, a valid allowlisted plan, and approval history for that plan version. Unique incident IDs make writes idempotent.

Episode facts are deliberately narrow: scenario, allowlisted actions, attempt count, fixed verified-simulation outcome, reasoning mode, and timestamp. No titles, logs, comments, prompts, free-form model conclusions, or secrets are persisted. Rejected, exhausted, failed, and unverified incidents are excluded. Retrieval uses same-scenario matching and most recent records, not vector search over episode prose.

If episode persistence fails after a verified resolution, the incident stays resolved but explicitly reports that memory was not saved. A new incident can retrieve verified facts written by a prior API process. This does not provide durable recovery of an interrupted workflow.

## MCP transport and tool contracts

The official MCP SDK (1.30.0) connects a `ClientSession` to a local `FastMCP` server over actual stdio, launching the existing virtual environment's Python with `-m app.integrations.mcp_server`; no shell invocation is used. The application creates the MCP client lazily without spawning a child during health checks. One session spans each workflow invocation (start or approval resume); discovery has its own session. Sessions and subprocesses close on completion or failure.

| Category | Tools |
| --- | --- |
| Read-only diagnostics | `get_server_metrics`, `get_server_logs`, `check_service_health`, `check_disk_usage`, `check_database_connections` |
| Retrieval and verification | `search_runbooks`, `retrieve_incident_memory`, `verify_recovery` |
| Simulated remediation | `restart_simulated_service`, `clear_simulated_cache`, `scale_simulated_resources` |

Monitoring, retrieval, diagnosis, execution and verification use these adapters. Diagnosis routes validated Gemini tool choices through the broker; mock diagnosis chooses its diagnostic deterministically. Existing direct adapter paths remain for isolated tests, not a silent fallback when production MCP fails.

The broker supplies strict typed context: incident/scenario, bounded observations, allowlisted plan/version, approval version, attempts and expiry. An HMAC authenticates that context with a per-client random secret. The server checks the signature, expiry and authorized tool before executing. Remediation additionally checks scenario-specific actions, exact approval version and remaining attempts. The child receives a minimal explicit environment with workspace-local caches; provider and tracing credentials are not forwarded, and the server does not load the root environment file.

Before simulated remediation, SQLite inserts a unique `(incident, version)` reservation into `.data/mcp_executions.sqlite3`. Duplicate attempts are rejected across separate subprocess sessions. Reservations remain after uncertain failures: this is at-most-once reservation, not a transactional exactly-once guarantee or restartable workflow. Never delete a reservation to force a retry.

Transport initialize/discovery/calls use bounded timeouts (30 seconds by default); each incident has a 24-call budget. Returned data is schema-validated, and episode actions are checked again. Errors fail closed without returning raw payloads. The client retains at most 2,400 sanitized history events with incident, agent, tool, scenario/plan version, status/error, duration, timestamp and approval version. The history API remains process-local; PostgreSQL mode persists call budgets and separate sanitized tool projections. These are not production durable audit records.

`GET /api/v1/tools` exposes typed discovery, and `GET /api/v1/tools/history` optionally filters by incident UUID. No public endpoint directly invokes a tool. The frontend registry/history panel uses these APIs and explicitly labels simulation and session closure.

## Approval and action boundaries

Planning validates the complete proposed plan before presenting it to the human. Every plan starts with `capture_snapshot`; the second action must match the incident scenario. Execution validates again and requires approval for the exact current plan version. Each revision clears approval and pauses at a new LangGraph interrupt. Rejection never executes the pending plan.

| Scenario | Recovery criterion | Allowed remediation choices |
| --- | --- | --- |
| high_cpu | cpu_percent <= 25 | throttle_worker / rebalance_workers |
| memory_exhaustion | memory_percent <= 45 | release_cache / recycle_worker |
| service_downtime | service_available = 1 | restart_service / restore_service_snapshot |
| disk_exhaustion | disk_percent <= 50 | rotate_logs / expand_simulated_volume |
| database_connections | connection_utilization <= 30 | reset_pool / resize_simulated_pool |

These identifiers are pure data transformations, never command strings. The snapshot action copies sample observations. Dynamic replanning receives failed metrics, previous actions, reflection, and citations; a live provider cannot repeat the immediately preceding ineffective action. Mock behavior remains deterministic. Human approval is still required after replanning.

Verification uses simulator metrics, never model claims, to decide success. Attempts are limited to 1–3 and graph recursion to 40. Unexpected provider/graph errors fail closed with sanitized error codes; no further action occurs after a failed state. A shared lock prevents duplicate/concurrent decisions from double execution.

## Operational limits

Use one backend worker. Knowledge storage has a separate lock; incident transitions and reads are serialized. Capacity is 100 active incidents and 100 runbooks; the UI uses selected-incident SSE with request/refresh snapshots as recovery. Long live calls can delay other incident requests.

Approvals, knowledge and tool endpoints are unauthenticated local-development controls. PostgreSQL mode is opt-in and fails startup if its configured database is unavailable; memory mode remains the explicit test default. Phase 6 adds relational projections, Alembic migrations, PostgreSQL LangGraph checkpoints and incident-scoped SSE, but does not add external remediation, Docker/CI, production authentication or deployment.

## Phase 6 persistence and workflow durability

`OPSPILOT_PERSISTENCE_BACKEND=postgresql` activates `PostgresIncidentRepository`, SQLAlchemy connection pooling, reviewed Alembic revisions `0001_phase6` and `0002_phase6_acceptance`, and the official `langgraph-checkpoint-postgres` `PostgresSaver`. `DATABASE_URL` is read from the ignored root `.env`; it is never displayed by health or settings responses. Configured PostgreSQL failures raise during startup and never fall back to in-memory storage. The default `memory` mode preserves the verified local test path.

The relational schema covers incidents, agent executions, remediation plans, approval decisions, tool executions, simulated infrastructure metric snapshots, audit events, verified episodes, provider token usage and workflow execution metadata. Existing Chroma and SQLite files are retained. No automatic destructive SQLite migration runs; migration/import must be an explicit, idempotent operation.

Each PostgreSQL workflow thread uses the incident ID as its LangGraph thread ID. Checkpoints include pending approval interrupts and plan versions. The existing MCP reservation ledger remains authoritative for simulated duplicate-remediation protection; PostgreSQL persistence does not claim exactly-once execution or replay an ambiguous mutation.

## Phase 6 real-time events

`GET /api/v1/incidents/{incident_id}/events` provides incident-scoped SSE with event IDs, heartbeat comments, `Last-Event-ID` replay within the bounded in-process hub, and a recovery snapshot from the authoritative incident repository. The frontend opens the stream only for a selected incident, deduplicates event IDs, and reports connected/reconnecting/unavailable state. Events carry validated incident snapshots and workflow/agent transitions, including user/model text; configuration credentials are excluded, but validation is not comprehensive DLP. Never submit secrets.

## Phase 6 monitoring limits

Metric snapshots are sourced only from the existing simulator observation contract and are labeled `simulated`. PostgreSQL mode stores timestamped snapshots with bounded retention settings. No host probes, cloud telemetry, real infrastructure commands or production monitoring integrations are present.

## Verification and references

[PROJECT_STATUS.md](../PROJECT_STATUS.md) records Phase 4 regression tests, real stdio security/integration tests, eight MCP-enabled HTTP workflows, real local embeddings and durable memory. Gemini-plus-MCP replanning is also tested with mocked model transport and real stdio. One bounded live workflow was attempted on 2026-12-18: tool selection succeeded, but structured diagnosis failed with `gemini_timeout_or_unavailable` / HTTP 503 (two requests, 221 reported tokens, one unknown-usage request). No remediation ran. Full remote end-to-end success and browser interaction verification are not claimed.

Implementation references: [LangChain Gemini structured outputs](https://docs.langchain.com/oss/python/integrations/chat/google_generative_ai), [Google model pricing](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite), and [LangGraph interrupts](https://reference.langchain.com/python/langgraph/types/interrupt). Current account eligibility and model availability must be rechecked before changing providers/models.


### Phase 6 recovery and concurrency details (2026-12-23)

Migrations are explicit CLI operations, not startup side effects. The application checks the Alembic head and checkpoint schema version before accepting PostgreSQL mode. The initial migration is frozen SQL; revision 0002 contains reviewed official checkpoint schema statements, approval uniqueness, durable call budgets and imported legacy reservation projections. Configured failures are sanitized and never switch to memory.

A transaction-scoped PostgreSQL advisory lock serializes incident transitions and recovery across repository instances. Node progress is checkpointed synchronously and projected into relational state; checkpoint/projection writes are separate transactions. Reads reconcile safe pending-approval and terminal checkpoints after a projection gap. Mid-transition uncertainty is terminal/review-required, never permission to replay a mutation. The original SQLite execution reservation ledger remains authoritative. This is not an exactly-once protocol or multi-worker deployment claim.

MCP call counts are reserved durably before calls in PostgreSQL mode. Sanitized tool projections are persisted separately from the process-local history API. Verified episode projections contain allowlisted actions/counts/mode/outcome only, not free-form plan descriptions. Simulator metric rows have bounded retention; token usage is one cumulative projection per incident.

SQLite import validates all records before an atomic idempotent copy. Sources open read-only; the imported execution table is evidence, not a replacement mutation ledger. Chroma and SQLite memory retrieval remain unchanged.

SSE uses thread-safe replay, restart-distinct IDs, non-cancelling heartbeat waits and cleanup on disconnect. Recovery reads share the incident transition lock with cursor capture. Replay is process-local; missing cursors and restarts get an authoritative snapshot. Event payloads contain validated incident state (including user/model text), not configuration credentials: do not submit secrets; schema validation is not comprehensive DLP. Only one backend worker is supported; there is no cross-worker SSE fanout.

PostgreSQL acceptance passed on 2026-12-23, including safe restart recovery, concurrent approvals, rollback, duplicate protection and legacy import. Final 0.6.0 regression and proxied SSE checks passed on 2026-12-24. Vite closes downstream SSE responses when the upstream connection closes; the frontend retries closed streams after downtime and recovers authoritative snapshots without replaying mutations. See dated evidence and limitations in [PROJECT_STATUS.md](../PROJECT_STATUS.md).
