# OpsPilot AI

**A local-first, human-approved multi-agent incident response demo.**

OpsPilot AI takes a simulated IT incident from diagnosis to an evidence-backed plan, pauses for human approval, executes an allowlisted simulation, and verifies the outcome. It demonstrates agent orchestration, retrieval-augmented reasoning, typed tool boundaries, durable workflow recovery, and a real-time operations UI.

**v0.6.0 · Phases 1–6 locally accepted · 74 backend tests · 45 frontend tests**

> **Simulation, not production automation.** Infrastructure metrics and remediation are simulated. No servers, cloud resources, or production databases are modified by remediation. Every execution requires approval of the exact current plan version. The default demo needs no API key or paid service.

## Features and engineering highlights

- **Eight modular agents:** supervisor, monitoring, knowledge retrieval, diagnosis, planning, execution, verification, and reporting, coordinated by LangGraph.
- **Human-in-the-loop control:** approval interrupts, stale-plan rejection, bounded replanning with fresh approval, rejection handling, and duplicate-execution protection.
- **Grounded reasoning:** five bundled runbooks, persistent Chroma retrieval with local MiniLM embeddings, and memory containing only verified simulator outcomes.
- **Actual MCP stdio integration:** 11 typed local tools. The broker owns signed arguments; the optional model can select bounded read-only diagnostics, never arbitrary commands or remediation tools.
- **Durable workflows:** opt-in PostgreSQL projections and LangGraph checkpoints, reviewed Alembic migrations, safe restart reconciliation, and concurrent-approval locking.
- **Real-time UI:** incident-scoped Server-Sent Events (SSE), reconnect/replay, recovery snapshots, and explicit connection status.
- **Operations dashboard:** incident management, agent visualization, simulated infrastructure monitoring, knowledge base, tool registry, approval center, reports, and settings. Static demo cards are distinguished from backend state.

## Architecture

```mermaid
flowchart LR
    Human[Human operator] --> UI[React dashboard]
    UI --> Vite[Vite API proxy]
    Vite --> API[FastAPI contracts and validation]
    API --> Service[Incident service]
    Service --> Graph[LangGraph agent workflow]
    Graph --> Approval{Exact-plan approval}
    Approval -->|Approved| Execution[Simulated execution agent]
    Graph --> Reasoning[Mock or optional Gemini]
    Graph --> Broker[Trusted MCP broker]
    Execution --> Broker
    Broker -->|Actual stdio| Tools[11 typed local MCP tools]
    Tools --> Simulator[In-memory infrastructure simulator]
    Tools --> RAG[Chroma and local MiniLM]
    Tools --> SQLite[SQLite episodes and execution ledger]
    Service --> PG[(Optional PostgreSQL projections)]
    Graph --> Checkpoints[(PostgreSQL or memory checkpoints)]
    Service --> SSE[Incident-scoped SSE]
    SSE -->|Via Vite| UI
```

HTTP contracts, business logic, persistence, external adapters, agents, and graph construction are separate layers. See [architecture and trust boundaries](docs/ARCHITECTURE.md) for transaction boundaries and recovery details.

## Agent workflow

1. **Supervisor** routes the incident to **Monitoring**, which collects simulated metrics and logs.
2. **Knowledge Retrieval** finds relevant runbooks and verified prior resolutions.
3. **Diagnosis** evaluates evidence; **Planning** produces a bounded, allowlisted plan.
4. **Human approval checkpoint** pauses execution. Approval applies only to that version; rejection goes to reporting without remediation.
5. **Execution** performs the approved simulation through the MCP boundary.
6. **Verification** checks simulator facts and returns to the supervisor. Failure can trigger a revised plan and **new approval**, within the 1–3 attempt limit.
7. **Reporting** records the terminal outcome. Only verified simulated recoveries become episodic memory.

Supported scenarios: high CPU, memory exhaustion, service downtime, disk exhaustion, and database connection exhaustion.

## Technology stack

| Layer | Technologies |
| --- | --- |
| Frontend | React 19, Vite 7, Tailwind CSS 4, native EventSource/SSE |
| API | Python 3.13, FastAPI, Pydantic, Uvicorn |
| Orchestration | LangGraph, LangChain, deterministic mock provider, optional Gemini adapter |
| Retrieval | Chroma, local CPU MiniLM embeddings, Markdown runbooks |
| Persistence | PostgreSQL, SQLAlchemy, Alembic, psycopg, LangGraph PostgreSQL checkpointer; retained SQLite ledgers |
| Tools | MCP over real stdio, schema validation, broker-owned arguments |
| Validation | pytest, Ruff, Vitest, Testing Library, HTTP/SSE/restart smoke scripts |

Pins are in [requirements.lock.txt](requirements.lock.txt) and [frontend/package-lock.json](frontend/package-lock.json). Verified development tooling: Python 3.13.0, Node.js 26.4.0, npm 11.4.2. Python is restricted to >=3.13,<3.14; the frontend declares Node.js >=22.12.0. A fresh-machine installation has not been independently verified.

## Quick start: mock mode, no API key

These commands target **Windows PowerShell**. Clone/download the repository and open its root directory. Install Python 3.13 and a compatible Node.js first.

### 1. Install on a new clone

Create an environment only if the checkout does not already have the project's root `.venv`. Existing contributors must reuse it.

```powershell
# New clones only; skip if .venv already exists.
py -3.13 -m venv .venv

& .\.venv\Scripts\python.exe -m pip install --cache-dir .data/pip-cache -r requirements.lock.txt
& .\.venv\Scripts\python.exe -m pip install --cache-dir .data/pip-cache --no-deps -e .
cd frontend
npm.cmd ci --cache .npm-cache
cd ..
```

These are setup instructions, not commands run during release preparation. Use `npm.cmd` on Windows; changing PowerShell execution policy is unnecessary.

### 2. Start the backend

```powershell
$env:OPSPILOT_LLM_PROVIDER='deterministic_mock'
$env:OPSPILOT_PERSISTENCE_BACKEND='memory'
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

### 3. Start the frontend in another terminal

```powershell
cd frontend
npm.cmd run dev -- --strictPort
```

- Dashboard: http://127.0.0.1:5173
- API documentation: http://127.0.0.1:8000/docs
- Independent health: http://127.0.0.1:8000/api/v1/health

Use one backend worker, keep both services on loopback, and stop with Ctrl+C. The static frontend build needs an `/api` reverse proxy. Health itself does not invoke models or query a database; an unavailable configured PostgreSQL instance still prevents application startup.

### 4. Walk through the demo

Open **Knowledge Base → Load bundled runbooks**, create a service-downtime incident, and start the workflow. Inspect the diagnosis and sources, approve the current plan, and watch verification/reporting through SSE. Reject another incident's plan to see the no-remediation path. Set simulated failures to 1 to demonstrate replanning with fresh approval.

First ingestion may download the free local MiniLM model (approximately 79 MB) into `.data/models/minilm`; cached embedding runs are local. Mock reasoning makes no Gemini requests, but first-time dependency/model downloads require network access.

## Optional PostgreSQL persistence

Default memory mode needs no database and loses active workflows on restart. For durability, provision a local PostgreSQL database/user. Copy [.env.example](.env.example) to `.env` **only if `.env` does not already exist**, then fill in settings locally:

```dotenv
OPSPILOT_LLM_PROVIDER=deterministic_mock
OPSPILOT_PERSISTENCE_BACKEND=postgresql
DATABASE_URL=postgresql://<local-user>:<url-encoded-password>@127.0.0.1:5432/<local-database>
```

Never commit/share the real URL. URL-encode special password characters. Apply migrations before starting PostgreSQL mode:

```powershell
& .\.venv\Scripts\python.exe -m alembic -c alembic.ini upgrade head
$env:OPSPILOT_LLM_PROVIDER='deterministic_mock'
$env:OPSPILOT_PERSISTENCE_BACKEND='postgresql'
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Startup checks schema versions; it neither auto-migrates nor falls back silently to memory. Existing SQLite files remain intact. The [legacy importer](scripts/migrate_sqlite.py) defaults to a dry run; `--apply` copies validated facts idempotently without replacing the authoritative SQLite execution ledger. Do not repeat an import merely to start the application.

## Optional Gemini integration

Mock mode needs no credentials. Gemini is explicitly opt-in through `OPSPILOT_LLM_PROVIDER=gemini` and a local `GEMINI_API_KEY`; a key's presence alone never enables live calls. The UI exposes provider/mode and available token usage. Provider failures never silently substitute another model.

**A successful live Gemini end-to-end workflow is not claimed.** The documented 2026-12-18 bounded attempt completed read-only tool selection but failed during diagnosis with `gemini_timeout_or_unavailable` / HTTP 503; no remediation ran. Phase 6 acceptance and public-release preparation made no live Gemini requests. Access, quotas, and billing eligibility depend on the account; no free-tier guarantee is implied.

## Verified results

These are **recorded local results**, not CI badges or new runs during release preparation. Full evidence is in [PROJECT_STATUS.md](PROJECT_STATUS.md).

| Check | Recorded result | Date |
| --- | --- | --- |
| Backend, including seven real PostgreSQL cases | **74 passed**, none skipped; 105.30 seconds | 2026-12-24 |
| Frontend | **45 passed**, 9 test files | 2026-12-24 |
| Frontend production build | Passed, 43 modules | 2026-12-24 |
| Ruff / dependency consistency | Passed / no broken requirements | 2026-12-24 |
| Direct and Vite-proxied health | `ok`, version `0.6.0`, mock/PostgreSQL runtime | 2026-12-24 |
| Proxied HTTP SSE | Framing, heartbeats, node updates, replay and gap recovery passed | 2026-12-24 |
| PostgreSQL HTTP workflows / memory | Eight workflow cases and memory smoke passed | 2026-12-23 |
| Restart / concurrent approval | Pending plan recovered; HTTP 200/409, one execution reservation | 2026-12-23 |
| SQLite import | 29 episodes / 33 reservations; idempotence and unchanged sources verified | 2026-12-23 |
| Browser reconnect | Recovered without manual refresh; browser unavailable for 2026-12-24 rerun | 2026-12-23 |

### Reproduce checks when needed

```powershell
& .\.venv\Scripts\python.exe -m pytest -q
& .\.venv\Scripts\python.exe -m ruff check backend scripts
& .\.venv\Scripts\python.exe -m pip check
cd frontend
npm.cmd test
npm.cmd run build
cd ..
```

Default tests use mock reasoning/memory and skip seven opt-in PostgreSQL cases. Set `$env:OPSPILOT_TEST_POSTGRES='1'` before pytest to include them; they create/clean up unique disposable schemas in the configured local database. Mocked model transport is distinct from actual PostgreSQL and MCP stdio integration.

With both servers explicitly in mock mode, [workflow smoke](scripts/smoke_workflows.py), [memory smoke](scripts/memory_smoke.py), and [SSE smoke](scripts/sse_smoke.py) exercise HTTP behavior and create simulated incidents. [Knowledge smoke](scripts/knowledge_smoke.py) checks real local embeddings. [Restart smoke](scripts/postgres_restart_smoke.py) supports `prepare`, `watch`, and `verify`; verification approves its prepared simulation, so do not repeat it against an already resolved fixture. Live Gemini scripts require separate explicit authorization.

## Safety boundaries and limitations

- **Simulated infrastructure only:** no host telemetry, shell execution, cloud control, or production remediation. Application PostgreSQL persistence is real; the database-failure incident scenario is simulated.
- **Human approval is mandatory:** client and server enforce the exact plan version and action allowlist. Changed plans need fresh approval; rejected plans never execute.
- **Constrained tools:** 8 diagnostic/retrieval/verification tools and 3 simulated remediation tools; no arbitrary tool-execution HTTP endpoint. The optional model selects only bounded read-only diagnostics; the broker supplies arguments.
- **Not production-ready:** no authentication, verified approver identity, production audit system, Docker deployment, or CI/CD pipeline. Keep the development API on loopback.
- **Single worker:** synchronous serialized transitions; 100 active incidents, 100 knowledge documents, 24 MCP calls per incident. SSE replay and the sanitized history API are process-local; PostgreSQL stores separate projections/checkpoints.
- **No exactly-once guarantee:** checkpoint/projection writes are separate transactions. Ambiguous interrupted mutations fail closed, not automatic replay. Never clear the SQLite duplicate-execution ledger to retry uncertainty.
- **Untrusted inputs:** retrieved documents, memories, and model output grant no execution authority. Validation/redaction are not comprehensive DLP; never submit secrets or private production data.
- **Verification gaps:** no complete live Gemini success, no new browser run on 2026-12-24, no clean-machine reinstall claim. Passing backend tests emitted 29 FastAPI/Alembic deprecation warnings.
- **Scope:** v0.6.0 stops at Phase 6. Phase 7 is not implemented.

## Repository guide

| Location | Responsibility |
| --- | --- |
| [API](backend/app/api), [schemas](backend/app/schemas) | HTTP contracts and validation |
| [Agents](backend/app/agents), [workflows](backend/app/workflows) | Agent behavior and graph construction |
| [Services](backend/app/services), [repositories](backend/app/repositories) | Business logic and persistence |
| [Integrations](backend/app/integrations), [core](backend/app/core) | External adapters and configuration |
| [Migrations](backend/migrations) | Reviewed database migrations |
| [Frontend](frontend/src) | Dashboard, API clients, stream subscriptions |
| [Runbooks](data/runbooks) | Versioned synthetic demonstration content |
| [Scripts](scripts) | Explicit local smoke checks and import utilities |

Credentials, environments, dependencies, model weights, SQLite databases, generated data, and builds are excluded by [.gitignore](.gitignore). The tracked environment template contains blank credentials/placeholders and safe defaults. Runtime storage belongs under `.data`, not the source runbooks directory.

Further reading: [project status](PROJECT_STATUS.md) · [architecture](docs/ARCHITECTURE.md) · [phase plan](PROJECT_PLAN.md) · [contributor instructions](AGENTS.md).
