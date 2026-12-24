# OpsPilot AI project plan

## Phase 1 — local foundation (implemented)

Existing Python 3.13 environment, Git initialization, independent FastAPI health endpoint, React/Tailwind dashboard, sample data, project structure, and foundation tests. Historical evidence is in [docs/VERIFICATION.md](docs/VERIFICATION.md).

## Phase 2 — multi-agent orchestration (implemented)

The user's explicit request superseded the original persistence-first ordering. Seven modular agents, typed state, LangGraph routing, deterministic mock reasoning, plan-version approval, bounded retries, simulated scenarios, workflow/history APIs, UI controls, and automated/HTTP tests were implemented.

## Phase 3 — real LLM integration, RAG, and memory (implemented)

- Explicit mock/Gemini selection using the root secret, a documented free-tier-capable model, structured outputs, timeout/retry/request limits, rate-limit handling, and usage accounting.
- Persistent local Chroma, free local MiniLM embeddings, five runbooks, ingestion/chunking/search/filtering/deletion, and a Knowledge Retrieval Agent.
- LangGraph working context, semantic runbook memory, and durable SQLite episodes containing only verified simulation facts.
- Provider-backed diagnosis, planning, reflection, and reporting, with citations and safe action validation.
- Frontend provider/evidence/source/memory displays and basic knowledge management.
- Offline regression/security tests, real local embedding checks, mock HTTP integration checks, and two small live Gemini smoke calls.

All remediation remains simulated and approval-gated. Verified results, file inventory, and limits are in [PROJECT_STATUS.md](PROJECT_STATUS.md). Live Gemini was smoke-tested for connectivity and structured diagnosis; full live-model workflows were deliberately not exercised.

## Phase 4 — local MCP integration (finalized, 0.4.0)

The previous plan did not contain a detailed Phase 4 checklist and still listed MCP as future work despite its implementation. The user's Phase 4 finalization request supplies the acceptance scope below. Existing agents and tools were retained, not rebuilt.

| Acceptance requirement | Result |
| --- | --- |
| Eleven typed tools, real stdio, discovery and frontend registry/history | Implemented; real transport and proxied HTTP checks passed |
| Allowlisted simulation, current-plan approval, rejection and duplicate protection | Passed client/server tests and HTTP workflow checks |
| Failed remediation and dynamic replanning | Passed with changed action, incremented plan version and fresh approval |
| MCP dependency lock | Synchronized to installed MCP 1.30.0 and dependencies; pip consistency passed |
| Direct/proxied health, eight mock workflows, RAG and memory | Passed |
| Regression tests, lint, frontend build | Passed; exact counts in status report |
| One bounded live Gemini + MCP workflow | Attempted once; read-only selection succeeded, structured diagnosis failed with `gemini_timeout_or_unavailable` / HTTP 503. No remediation ran. Full live success is not claimed |
| Browser verification when available | Unavailable: browser runtime listed no browsers |
| Version, documentation and Git hygiene | 0.4.0; documentation synchronized; generated files and credentials ignored; no push |

Phase 4 local acceptance is complete with the explicitly reported provider-availability and browser-verification exceptions permitted by the request. A successful full live Gemini workflow remains unverified, not a hidden pass. No Phase 5 work was started.

## Phase 5 — enterprise operations workspace (implemented, 0.5.0)

Phase 5 was implemented on top of the completed Phase 4 contracts without recreating backend orchestration or MCP functionality:

- Enterprise dashboard shell with responsive sidebar navigation, breadcrumb context, local API health strip, polling controls, theme preference, accessibility skip link, and simulation-only safety messaging.
- Overview command center with incident summary cards, approval count, simulated infrastructure metrics, recent incidents, MCP activity and agent readiness.
- Incident Management with searchable/filterable incident inventory, scenario/provider/status controls, explicit severity limitation, simulated incident creation, workflow evidence and comparison view.
- Agent Orchestration with eight-agent workflow visualization, separate human approval checkpoint, conditional replan/rejection paths, recorded history/tool-call inspector and accessible node names.
- Infrastructure Monitoring with explicitly simulated CPU, memory, disk and service-health snapshots; no host telemetry is implied.
- Knowledge Base, MCP Tool Registry, Human Approval Center, Reports and Analytics, and Settings pages using existing API contracts and truthful empty/error states.
- Frontend regression coverage and production build verified; no live Gemini requests, paid billing, real infrastructure operations, authentication, persistence expansion or Phase 6 work added.

Phase 5 acceptance results and limitations are recorded in [PROJECT_STATUS.md](PROJECT_STATUS.md). Any real infrastructure operation requires separate explicit authorization.

## Phase 6 — PostgreSQL persistence, durable workflows and real-time monitoring (accepted, 0.6.0)

- Implemented opt-in SQLAlchemy/Alembic PostgreSQL relational schema, pooled repository and official LangGraph PostgreSQL checkpointer wiring. Configured database failures fail closed; memory mode remains the test default.
- Implemented bounded incident-scoped SSE with event IDs, heartbeat, reconnect-compatible `Last-Event-ID`, recovery snapshots and frontend deduplication/connection indicators.
- Implemented Phase 6 relational model coverage, simulator metric persistence projection, unit tests and environment/dependency documentation while preserving Chroma and legacy SQLite memory.
- 2026-12-23: PostgreSQL service is installed/running, but the configured URL fails connectivity and does not parse as a loopback endpoint. Added explicit checkpoint migrations, database transition locking, reconciliation, durable call budgets, safe SQLite import and seven isolated PostgreSQL tests. Mock regressions and actual HTTP SSE replay/heartbeat tests pass.
- 2026-12-23 continuation: connection corrected; migrations applied; seven real PostgreSQL tests passed; legacy import copied 29 episodes/33 reservations idempotently without changing sources. Workflow/memory, restart recovery, concurrent approvals (200/409), duplicate protection and browser SSE reconnect passed. Vite proxy stream-close and frontend reconnect retry fixes were verified.
- 2026-12-24 final release: 74 backend tests (including PostgreSQL), 45 frontend tests, production build, Ruff, pip check, direct/proxied 0.6.0 health and actual proxied SSE smoke passed. Package/runtime metadata is 0.6.0. Earlier browser acceptance is historical; today's browser runtime is unavailable. See the status report for exact evidence and remaining limitations.

Phase 6 does not include production authentication, Docker, CI/CD, deployment, live Gemini calls or real infrastructure operations. Do not start Phase 7.
