# OpsPilot AI project status

Last updated: **2026-12-26**

## Authentication redesign — 2026-12-26

Implemented and browser-verified the authentication redesign without changing dashboard presentation or workflow contracts.

- Replaced the stretched dark sign-in form with a responsive enterprise auth card: purple/white gradient, organic wave decoration, OpsPilot AI branding, icon inputs, password visibility controls, polished focus/hover states and mobile layout.
- Added sign-in/sign-up tabs. Sign-in accepts username or email, has client-side password requirements, remember-me cookie handling, loading/error states and secure HttpOnly cookie sessions. No password-recovery link was added because no secure email recovery infrastructure exists.
- Added server-validated registration for full name, username, email, password and confirmation. New users are assigned `Viewer` server-side; role is not accepted from the public registration payload. Duplicate username/email returns `409` and is shown in the form.
- Added PostgreSQL auth tables and a PostgreSQL-backed auth service for explicit `OPSPILOT_PERSISTENCE_BACKEND=postgresql`; memory/default development mode continues using the existing `.data/auth.sqlite3` store. Passwords remain scrypt-hashed, refresh tokens rotate and are revocable, JWTs now include a unique `jti`, and auth audit events remain recorded.
- Fixed the generic validation experience by aligning frontend payloads with backend Pydantic contracts. Also fixed a pre-existing React hook-order crash revealed after successful login by moving auth-gated returns after unconditional hooks.
- Follow-up browser validation now identifies invalid autofilled usernames (for example an email entered into the username field) inline, and normalizes structured backend validation errors instead of showing only a generic banner.
- Auth 422 responses now expose only safe field/message pairs to the auth form; the browser verified `not-an-email` renders inline as `Enter a valid email address.` while non-auth validation remains generic.
- Updated the auth visual palette to match the existing dashboard: green/teal gradients, white surfaces, green focus states, tabs, icons, strength bars and CTA shadows. Frontend production build passed after the palette change.
- Reduced the minimum password length from 12 to 8 characters consistently in backend registration/login schemas and frontend strength validation, while retaining mixed-case, number, symbol, hashing and session protections.

### Actual validation

| Date | Check | Actual result |
| --- | --- | --- |
| 2026-12-26 | Focused backend auth tests | **2 passed**; one JWT rotation edge case fixed by adding unique `jti` claims |
| 2026-12-26 | Frontend tests | **45 passed**, 9 files |
| 2026-12-26 | Frontend production build | **Passed**, Vite 7.3.8 |
| 2026-12-26 | Browser sign-up/login | New Viewer registration succeeded and redirected to the existing dashboard; email login succeeded; invalid credentials returned `401` with `Invalid credentials`; duplicate registration returned `409` with `Username or email is already registered` |
| 2026-12-26 | Browser layout | Desktop auth card, sign-in/sign-up states, password controls and dashboard handoff inspected in the shared local browser; mobile viewport not separately inspected |
| 2026-12-26 | PostgreSQL runtime | Auth implementation and migration added; no PostgreSQL-backed runtime check claimed in this session |

Modified auth-related files: `backend/app/api/auth.py`, `backend/app/services/auth.py`, `backend/app/main.py`, `backend/migrations/versions/0002_phase6_acceptance.py`, `frontend/src/api/auth.js`, `frontend/src/components/Login.jsx`, `frontend/src/styles.css`, and `frontend/src/App.jsx`. No Gemini calls, deployment, GitHub push, or dashboard redesign was performed.

Current phase: **Phase 7 — implementation complete; acceptance blocked by local toolchain availability**

Application version: **0.6.0** (Phase 7 version bump deferred until acceptance)

Default reasoning: **deterministic_mock**. All infrastructure operations remain simulated and approval-gated. **Phases 1–6 are locally accepted with the limitations below. Phase 7 has not started.**

## Public GitHub release preparation — 2026-12-24

Packaging only for the existing **v0.6.0** implementation; no application functionality or Phase 7 changes. The recruiter-facing [README](README.md) now includes the feature overview, Mermaid architecture, eight-agent workflow, technology stack, new-clone/mock/PostgreSQL setup, recorded verification results, and explicit simulation/approval/production limitations. No dependencies were installed, no completed tests were rerun, and no live API calls were made during this preparation.

- Expanded [.gitignore](.gitignore) to cover additional environments/caches, SQLite/database files and backups, model weights, generated data/builds/reports, and private-key/credential files. Synthetic source runbooks remain versioned.
- Reviewed [.env.example](.env.example): API key is blank, database URL uses explicit placeholders, and other values are safe local defaults. The existing ignored root environment file was not modified.
- Scanned 129 publishable source/configuration/documentation files using credential-pattern checks, comparison with existing local secrets without printing them, literal/URL inspection, and a high-entropy check. Lockfile integrity strings are excluded from the high-entropy heuristic, not from credential-pattern/existing-secret checks. Flagged test strings were inspected as synthetic rejection/redaction/unreachable-database fixtures; no real source credential was detected. This is a bounded local scan, not a guarantee that every possible secret format is detectable.
- Final worktree and staged-index scans both found no detected secrets across 129 files. Only the reviewed manifest was staged; 17 exclusion probes passed and the README's local links resolved. Local scanner/manifest output is ignored under `.data`. Recheck final documentation edits before the initial commit. Existing application source is unchanged; its pre-existing blank line at the end of the relational model file is retained.
- Initial commit preparation is local only. No repository was created remotely, no tag/release was published, and no push was performed. Existing dated test evidence below remains unchanged; clean-machine setup and a successful full live Gemini workflow remain unverified.

## Phase 6 final handoff — 2026-12-24

Resumed the interrupted 2026-12-23 acceptance session from its last command, `npm.cmd run dev -- --strictPort`, rather than repeating implementation or importing SQLite again. The earlier blocked status below was stale: the connection had been corrected, migrations applied and version metadata updated before that session ended. No root credentials were printed or modified.

### Completed functionality and architecture

- Opt-in PostgreSQL relational projections and official LangGraph PostgreSQL checkpoints through reviewed Alembic revisions `0001_phase6` / `0002_phase6_acceptance`; configured database failures stop startup, with no memory fallback.
- Safe pending-plan/terminal recovery, transaction-scoped advisory locking, unique approvals, durable MCP call budgets, sanitized tool/usage projections and bounded simulated metric storage. Uncertain mutations fail closed; no exactly-once or multi-worker claim.
- Read-only-source, validated, transactional and idempotent SQLite import. The existing SQLite duplicate-execution ledger remains authoritative and was not cleared or replaced.
- Incident-scoped SSE with per-node updates, heartbeats, bounded replay and restart/gap snapshots. Vite closes downstream streams when upstream closes; frontend retries closed streams after downtime and recovers current state without replaying mutations.
- Existing eight agents, 11 MCP tools over actual stdio, Chroma/local embeddings, SQLite episodic retrieval and exact-plan approval remain intact. Architecture: React/Vite → FastAPI → incident service/LangGraph → PostgreSQL projections/checkpoints and MCP stdio → local simulator/Chroma/SQLite.

### Verification evidence

| Date | Check | Actual result |
| --- | --- | --- |
| 2026-12-24 | Final backend release suite, `OPSPILOT_TEST_POSTGRES=1` | **74 passed**, none skipped, 105.30 seconds; includes seven real local PostgreSQL cases |
| 2026-12-24 | Frontend tests / production build | **45 passed**, 9 files / passed, 43 modules |
| 2026-12-24 | Ruff (`backend scripts`) / pip check | Passed / no broken requirements |
| 2026-12-24 | Runtime and installed package | Direct and Vite-proxied health both `ok`, **0.6.0**; installed editable package **0.6.0**; runtime explicitly `deterministic_mock` / `postgresql` |
| 2026-12-24 | Actual proxied HTTP SSE | Passed framing, two idle heartbeats, per-node events, reconnect replay and gap snapshot recovery |
| 2026-12-24 | Browser | Runtime reported **No browser is available**; no new visual acceptance claimed |
| 2026-12-24 | Git hygiene | Root `.env`, both environments, `.data`, frontend build and dependencies ignored; `.env` untracked; no commit/push/deployment |
| 2026-12-23, recovered prior-session evidence | Online migrations and real PostgreSQL tests | Migrations applied; all seven tests passed, including recovery/concurrency/rollback/duplicate/import coverage |
| 2026-12-23, recovered prior-session evidence | Existing SQLite import | **29 episodes, 33 reservations** imported; repeat import added no duplicates; original source files unchanged |
| 2026-12-23, recovered prior-session evidence | PostgreSQL HTTP workflow and memory smoke | Eight workflow cases and memory smoke passed; not repeated in this documentation/final-release continuation |
| 2026-12-23, recovered prior-session evidence | Actual server restart/concurrent HTTP approval | Pending plan recovered; approvals returned **200/409**, exactly one ledger reservation; durable projections/budget and SSE recovery verified |
| 2026-12-23, recovered prior-session evidence | Browser reconnect after fix | Browser recovered to resolved state without manual refresh; upstream-close and downtime-retry fixes verified |

Local embedding relevance was verified by the earlier five-query persistent-Chroma smoke recorded below; no new embedding or live Gemini request was made today. Prior-session evidence is explicitly distinguished from today's reruns.

### Files and installed stack

Phase 6 implementation files are inventoried in the dated sections below. Additional final-acceptance files: [restart smoke](scripts/postgres_restart_smoke.py), [SSE proxy close handling](frontend/sseProxy.js), [proxy regression tests](frontend/src/api/sseProxy.test.js), [Vite configuration](frontend/vite.config.js), [subscription/retry hook](frontend/src/hooks/useIncidents.js) and [hook tests](frontend/src/hooks/useIncidents.test.jsx). Version 0.6.0 is synchronized in Python/runtime health/test and frontend package/lock metadata.

This final continuation modified only [README](README.md), [architecture](docs/ARCHITECTURE.md), [phase plan](PROJECT_PLAN.md) and this report, plus ignored outputs from checks. No dependency installation or lockfile change was needed today. Existing root Python **3.13.0** environment retained; installed application **0.6.0**, SQLAlchemy **2.1.10**, Alembic **1.20.1**, psycopg **3.3.10**, psycopg-pool **3.3.4**, langgraph-checkpoint-postgres **3.3.0**; frontend Vite **7.3.8**, Vitest **5.1.2**. Remaining stack versions and prior dependency installation history are below. Consistency was verified, not a clean-machine reinstall.

### Run instructions and remaining limitations

Both loopback servers were started for final checks. From the root, set `$env:OPSPILOT_LLM_PROVIDER='deterministic_mock'` and `$env:OPSPILOT_PERSISTENCE_BACKEND='postgresql'`, then run `& .\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000`. From `frontend`, run `npm.cmd run dev -- --strictPort`. Dashboard: http://127.0.0.1:5173. Existing local database configuration stays in ignored `.env`; do not repeat the completed import just to start the app. New database setup requires explicit Alembic upgrade as described in README.

For regression checks, use the root interpreter with `-m pytest -q` (set `OPSPILOT_TEST_POSTGRES=1` to include isolated PostgreSQL tests), `-m ruff check backend scripts`, and `-m pip check`; run `npm.cmd test` and `npm.cmd run build` from `frontend`. HTTP smokes require both servers and mock mode. VS Code task lookup was unavailable today; direct terminal launches succeeded. Sandbox process startup failed, so approved commands ran outside it; no global Git configuration was changed.

- No remaining Phase 6 implementation/acceptance task; **stop before Phase 7**.
- Single backend worker, local unauthenticated controls, simulated infrastructure only. SSE replay and tool-history API are process-local; PostgreSQL tool projections are not a production audit system.
- Checkpoint/projection writes are separate transactions; ambiguous execution fails closed, not automatic replay. SQLite remains necessary for duplicate protection and episodic retrieval.
- Backend tests emitted 29 existing FastAPI shutdown-event/Alembic configuration deprecation warnings; no failures. Today's browser unavailable check and historical incomplete live Gemini workflow remain explicit limitations.
- No paid APIs, live Gemini calls, billing changes, real infrastructure remediation or deployment in this continuation.

## Historical status snapshots (superseded)

Everything below preserves dated earlier evidence. Statements that PostgreSQL is blocked, version remains 0.5.0, or a later phase must not start describe those earlier checkpoints, not the current Phase 6 handoff above.

## Phase 6 continuation - 2026-12-23 (not accepted)

**Current result:** PostgreSQL service `postgresql-x64-19` is running, but the configured `DATABASE_URL` failed connectivity with `OperationalError`. A redacted parser check confirmed the expected database/user names but **the parsed host is not loopback and its TCP endpoint is unreachable**. No URL, password, root key, or raw connection exception was printed. The user was asked to correct the URL locally (including URL-encoding special password characters), without sharing credentials. The root environment file was not modified.

**Version remains 0.5.0.** Database migrations were generated offline, not applied. PostgreSQL acceptance, database import, and version 0.6.0 remain blocked. No Phase 7 work or live Gemini request occurred. The sections below this continuation are dated historical evidence, not current PostgreSQL acceptance.

### Changes implemented in this continuation

- Added credential-safe SQLAlchemy/psycopg URL adaptation; Alembic CLI loads the root configuration without displaying it. Database URLs are excluded from settings serialization.
- Froze the original relational migration instead of importing mutable ORM metadata. Added revision `0002_phase6_acceptance`: unique incident/plan approvals, durable MCP call budgets, legacy reservation projections, and the official PostgreSQL checkpointer schema through version 9. Checkpointer SQL is explicit and transactional; application startup now checks migration versions rather than silently migrating.
- Added PostgreSQL transaction-scoped advisory locking across independent repository instances, cumulative token-usage projections, bounded simulator metric retention, and sanitized tool execution projections. PostgreSQL mode still requires acceptance; these are implemented, not runtime-verified database guarantees.
- Added durable-checkpoint reconciliation for pending approvals and completed snapshots. An interrupted transition between safe boundaries fails closed; it does not automatically replay potentially uncertain remediation. The original SQLite duplicate-execution ledger remains authoritative and is never cleared.
- Changed workflow invocation to synchronous-checkpoint, node-by-node streaming. SSE now has real newline framing, thread-safe bounded replay, surviving idle heartbeats, cancellation cleanup, missing-incident errors, reconnect replay, and gap/restart snapshot recovery. Snapshot reads and cursors share the transition lock.
- Fixed frontend event deduplication across selected incidents, bounded its retained IDs, displayed connection failures accurately, and replaced stale no-stream/restart-loss labels with persistence-aware wording. Runtime metadata includes only non-secret persistence and stream modes.
- Added dry-run-by-default, read-only-source SQLite import. Only schema-validated simulator episode facts and UUID/version execution reservations are copied transactionally and idempotently; free-form fields are rejected. Existing SQLite sources and MCP retrieval remain intact.
- Added seven opt-in real PostgreSQL integration tests using unique disposable schemas, plus SSE transport and frontend subscription tests. Tests force mock/memory defaults before application import, independent of the root environment.

### Actual validation in this continuation

| Check | Actual result |
| --- | --- |
| PostgreSQL service | Running; local service discovered |
| Configured database connectivity | **Failed**; redacted diagnostics above; no successful authentication or database query claimed |
| Alembic revisions | **Offline SQL generation passed** for `0001_phase6` and `0002_phase6_acceptance`; no online upgrade performed |
| Backend regression | **65 passed, 7 skipped**, latest full run 49.62 seconds; PostgreSQL cases are the skipped tests |
| Frontend regression | **40 passed**, 8 test files |
| Frontend build | Passed, 43 modules |
| Ruff / pip check | Passed / no broken requirements |
| Direct and Vite-proxied health | Passed in explicitly forced mock/memory mode; version 0.5.0 |
| HTTP workflow/MCP integration | Eight cases passed on the updated streaming backend: five recoveries, fresh-approval replanning, bounded exhaustion, rejection; discovery of 11 tools, scoped history, stale/pre-start/duplicate rejection passed |
| Real local embeddings | Five relevance queries and persistent Chroma reopen passed; not mocked embeddings |
| HTTP RAG/memory | Citations, verified save, independent SQLite read, subsequent incident recall and rejection passed |
| Actual HTTP SSE through Vite | Passed framing, two idle heartbeats, per-node events, reconnect replay, gap snapshot recovery |
| SSE unit integration | Heartbeat survival, background-thread delivery, replay, restart snapshot, framing, missing-incident response and cleanup passed; final focused Phase 6/SSE run after the snapshot/cursor lock fix: **7 passed in 3.06 seconds** |
| SQLite source dry run | **29 verified episodes, 33 execution reservations** validated; `applied: false`; source files unchanged by importer |
| PostgreSQL restart/concurrency/rollback/duplicate/import tests | Implemented but **not executed against a working database**; not passing acceptance evidence |
| Browser | Built-in in-app browser opened the dashboard and inspected incident history with **SSE connected**; skill runtime independently reported no browser. No PostgreSQL-backed browser/restart claim |
| Credentials / environment | Root Python **3.13.0 .venv** retained; attached `.venv-1` is Python 3.14.6 and was not used; no dependencies installed/upgraded or lockfile changes needed |
| Git hygiene | Root `.env`, both environments, SQLite files and generated builds ignored/untracked; no commit, push or deployment |

### Files added / modified

New: [database URL helpers](backend/app/core/database.py), [acceptance migration](backend/migrations/versions/0002_phase6_acceptance.py), [legacy importer](backend/app/repositories/legacy_import.py), [import CLI](scripts/migrate_sqlite.py), [SSE HTTP smoke](scripts/sse_smoke.py), [PostgreSQL tests](backend/tests/test_postgres.py), [SSE tests](backend/tests/test_sse.py), [subscription tests](frontend/src/hooks/useIncidents.test.jsx).

Modified: [configuration](backend/app/core/config.py), [application startup](backend/app/main.py), [Alembic environment](backend/migrations/env.py), [frozen baseline migration](backend/migrations/versions/0001_phase6_persistence.py), [models](backend/app/repositories/models.py), [PostgreSQL repository](backend/app/repositories/postgres.py), [episode validation](backend/app/repositories/memory.py), [MCP client](backend/app/integrations/mcp_client.py), [incident service](backend/app/services/incidents.py), [event hub](backend/app/services/events.py), [incident API](backend/app/api/incidents.py), [runtime API](backend/app/api/knowledge.py), [test defaults](backend/tests/conftest.py), [Phase 6 tests](backend/tests/test_phase6.py), [incident hook](frontend/src/hooks/useIncidents.js), [dashboard](frontend/src/App.jsx), [workflow panel](frontend/src/components/WorkflowPanel.jsx), [dashboard views](frontend/src/dashboard/DataViews.jsx), this report, [plan](PROJECT_PLAN.md), [README](README.md), and [architecture](docs/ARCHITECTURE.md). Existing agents, eleven tools, transport, simulator, and package versions were retained.

Temporary mock/memory backend and Vite test servers were stopped after verification. The configured database URL still failed the loopback parser check at handoff. No online migration or database import was attempted against that endpoint.

### Remaining acceptance and run instructions

1. Correct the ignored root `DATABASE_URL` locally to the intended loopback PostgreSQL endpoint. URL-encode password characters; never send the URL or password in chat. Keep `OPSPILOT_PERSISTENCE_BACKEND=postgresql` for database acceptance and `OPSPILOT_LLM_PROVIDER=deterministic_mock`.
2. Run the reviewed migrations, then opt into the isolated PostgreSQL suite. The test role needs permission to create/drop its random `phase6_test_*` schemas inside the configured database; it does not create/drop the database or erase public application data.
3. Run the SQLite dry run, then the explicit import and rerun it to establish idempotence on actual PostgreSQL. Preserve both source SQLite files and the original execution ledger.
4. Start both servers in PostgreSQL/mock mode and rerun workflow, memory, embedding and SSE HTTP checks. Verify server/process restart recovery and pending approvals with real PostgreSQL, then browser integration.
5. Only after acceptance passes, synchronize package/API/test metadata and installed application version to **0.6.0**. Do not begin Phase 7.

```powershell
& .\.venv\Scripts\python.exe -m alembic -c alembic.ini upgrade head
$env:OPSPILOT_TEST_POSTGRES='1'
& .\.venv\Scripts\python.exe -m pytest -q
Remove-Item Env:OPSPILOT_TEST_POSTGRES
& .\.venv\Scripts\python.exe scripts/migrate_sqlite.py
& .\.venv\Scripts\python.exe scripts/migrate_sqlite.py --apply
$env:OPSPILOT_LLM_PROVIDER='deterministic_mock'
$env:OPSPILOT_PERSISTENCE_BACKEND='postgresql'
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
# In a second terminal: cd frontend; npm.cmd run dev -- --strictPort
# With both servers running: run scripts/smoke_workflows.py, memory_smoke.py and sse_smoke.py
```

### Remaining limitations

- PostgreSQL-backed code is not accepted until real database tests pass; there may be database-specific defects not detectable in memory-mode regressions.
- No exactly-once execution guarantee. Unknown/in-flight mutations require review and fail closed; no automatic mutation retries. SQLite remains the authoritative MCP reservation store and memory retrieval source, with PostgreSQL projections/import alongside it.
- One backend worker remains the supported deployment. The database lock serializes transitions across independent connections, but SSE replay and tool-history API remain process-local. Cross-worker event fanout is not implemented.
- SSE reconnect across a process restart recovers a repository snapshot, not every lost process-local event. Metric storage is bounded simulator snapshots, not live infrastructure telemetry.
- Incident capacity remains 100 total stored records; restart does not clear PostgreSQL capacity. No automatic retention/deletion of incidents or checkpoints is provided.
- FastAPI emits 16 existing shutdown-hook deprecation warnings in the full test run; resource cleanup remains registered, but lifespan modernization is pending.
- No authentication, production authorization, deployment, real infrastructure execution, live Gemini tests or Phase 7 work.

---

## Historical Phase 4 acceptance summary

The existing eight agents and eleven MCP tools were retained, not recreated. Phase 4 local functionality is verified. The requested single live Gemini workflow was attempted but did not complete because structured diagnosis returned a provider availability/timeout error. Browser verification was unavailable. These are explicit verification limitations, not passing live/browser results.

The prior project plan had no detailed original Phase 4 checklist and incorrectly listed implemented MCP work as future work. The user's Phase 4 finalization requirements were used as the acceptance baseline and are now reflected in [PROJECT_PLAN.md](PROJECT_PLAN.md).

| Requirement | Implementation and evidence |
| --- | --- |
| Actual MCP communication | Official MCP SDK 1.30.0, local FastMCP server and real stdio ClientSession; no fake transport in MCP integration tests |
| Tool discovery | All 11 named tools discovered with input/output schemas through the Vite proxy |
| Agent integration | Existing monitoring, retrieval, diagnosis, execution and verification nodes call MCP; no agents rebuilt |
| LLM-based tool selection | Gemini selects one or two distinct allowlisted read-only diagnostics with empty arguments; trusted broker supplies context. Live selection succeeded, but full live reasoning did not complete |
| Approval and safety | Client/server allowlists, expiring signed requests, current-plan approval, bounded attempts and calls; unauthorized, malformed and expired requests rejected |
| Duplicate prevention | Durable SQLite incident/plan-version reservation rejects repeat remediation across stdio sessions; API stale/duplicate transitions return 409 without additional tool calls |
| Failed remediation/replanning | Real MCP mock workflow changed action after failed verification, incremented plan version and required fresh approval |
| Tool history/frontend | Existing registry and history panel displays sanitized process-local events; API filtering and event fields verified. Interactive browser verification unavailable |
| RAG and persistent memory | Five real MiniLM relevance queries passed; Chroma reopened; MCP-backed HTTP source citations, verified SQLite save, independent read and retrieval in a later incident passed |
| Dependency lock | Installed MCP and dependencies synchronized into requirements.lock.txt; dependency consistency passed |
| Version/docs/Git | Version 0.4.0 across package/API/health metadata; requested documents synchronized; credentials/generated data ignored; no commit, push or deployment |

## Verification — 2026-12-18

| Check | Actual result |
| --- | --- |
| Full backend regression suite | **58 passed in 42.03 seconds**, final 0.4.0 run; includes Phase 1–3 regressions, real stdio safety tests and mocked-Gemini/real-MCP replanning integration |
| Full frontend regression suite | **22 passed**, 5 test files |
| Ruff, backend and scripts | Passed |
| pip dependency consistency | No broken requirements |
| Lockfile verification | All **123** locked third-party package versions match the installed environment; complete package-name set matches exclusions; offline pip dry run satisfied |
| Frontend production build | Passed, 36 modules transformed |
| Direct health, Vite-proxied health and frontend HTTP | Passed; both health endpoints report **0.4.0** after backend restart; mock mode and 11-tool discovery rechecked |
| MCP-enabled HTTP workflows | **8 cases passed**: five scenario recoveries, failure/replan/recovery, bounded exhaustion, rejection |
| HTTP security/observability checks | 11 tools, typed schemas, incident-scoped history, no execution before approval, fresh approval after replan, pre-start/stale/duplicate approvals rejected |
| MCP security regression tests | Real stdio malformed/signature/expiry/approval rejection; replay prevention across subprocess sessions; unavailable server and timeout cleanup; unsafe model tool choices rejected |
| Additional offline coverage | Positive Gemini-style selection/replanning over real MCP with mocked LLM; child environment excludes provider credentials; 24-call budget fails before transport and records failure |
| RAG and memory HTTP smoke | Passed: citations, verified save, independent SQLite read, new-incident recall, rejection |
| Real local embedding smoke | Five unfiltered top-result matches and scenario filters passed; persistent Chroma reopened |
| Live Gemini + MCP workflow | **Incomplete**, one bounded attempt; details below |
| Browser interaction/visual checks | **Unavailable**: browser runtime reported no browser and discovery returned an empty list. No visual pass claimed |

Automated model tests use fake Gemini responses; their success is not evidence of remote-model availability. MCP tests use actual local subprocess communication. Unit retrieval tests use a lightweight test embedding; the separate knowledge smoke uses real CPU MiniLM. HTTP scripts refuse live reasoning mode and use simulated incidents through normal version-bound approval APIs.

### Single bounded live Gemini attempt

Ran [gemini_mcp_workflow_smoke.py](scripts/gemini_mcp_workflow_smoke.py) once with the existing root key, `gemini-3.5-flash-lite`, at most five requests, zero retries and one service-downtime simulation.

- Read-only model tool selection succeeded and was executed through actual MCP.
- Structured diagnosis then failed with **`gemini_timeout_or_unavailable`**, application HTTP status **503**.
- Provider usage: **2 request attempts; 197 reported input + 24 reported output = 221 reported tokens; 1 unknown-usage request**. This is not a complete token total for both attempts.
- **6 MCP calls** were recorded before failure. Approval, remediation, verification/reporting and memory save were not reached for this incident.
- The sanitized adapter does not distinguish timeout from other transient unavailability in this code. There is no evidence to label this a quota/429 failure or assert a more specific upstream cause.
- No retry, paid-model substitution, billing enablement or credential modification was performed. The running backend remained in mock mode.
- Full live Gemini + MCP completion remains unverified. A future explicitly authorized bounded rerun is required to establish it.

Google's [pricing documentation](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite) lists the configured model's free tier; an API response or token count does not prove this account's billing tier. No account billing settings were inspected or changed.

## Completed functionality and architecture

`React/Tailwind -> Vite proxy -> FastAPI -> incident service -> LangGraph -> existing agents -> MCP client -> actual stdio -> local FastMCP server -> simulated tools / Chroma / SQLite`

- **Phase 1:** independent deterministic health endpoint, dashboard and local development foundation.
- **Phase 2:** supervisor-led orchestration, typed state, version-bound approval interrupts, bounded attempts, reflection/replanning, reporting and history.
- **Phase 3:** explicit Gemini/mock reasoning, structured outputs and citation checks, local persistent Chroma/MiniLM RAG, Knowledge Retrieval Agent, verified episodic memory, provider/error/token displays.
- **Phase 4:** actual MCP transport, typed discovery, bounded read-only model tool selection, trusted signed arguments, simulated execution with approval and durable replay protection, tool history and frontend registry integration.

### Eleven existing MCP tools

| Group | Tools |
| --- | --- |
| Read-only diagnostics | `get_server_metrics`, `get_server_logs`, `check_service_health`, `check_disk_usage`, `check_database_connections` |
| Retrieval/verification | `search_runbooks`, `retrieve_incident_memory`, `verify_recovery` |
| Approval-gated simulation | `restart_simulated_service`, `clear_simulated_cache`, `scale_simulated_resources` |

Discovery and history use `/api/v1/tools` and `/api/v1/tools/history?incident_id={uuid}`. There is no arbitrary tool-execution HTTP endpoint. Gemini cannot request remediation tools or arbitrary arguments. Health does not spawn MCP, invoke models, require credentials or access databases.

### Persistence and limits

- `.data/chroma` and `.data/models/minilm`: persistent runbooks/vectors and cached local CPU embedding model.
- `.data/episodes.sqlite3`: verified simulator facts only; no titles, logs, comments, prompts, free-form model reports or credentials.
- `.data/mcp_executions.sqlite3`: unique incident/plan-version reservations before effects. Duplicate protection survives stdio session restarts, but does not provide exactly-once transactions or recover interrupted workflows.
- Active incidents, LangGraph checkpoints, tool call budgets and tool history remain process-local. History retains at most 2,400 events; MCP calls are capped at 24 per incident. Restart loses pending workflows and process-local history.
- One backend worker, synchronous serialized transitions, 100 active incident records, 100 knowledge documents. Local endpoints have no authentication; keep them bound to loopback.
- All retrieved/model data remains untrusted. Pattern-based credential detection is not comprehensive DLP. Do not submit secrets.
- No PostgreSQL, real infrastructure execution, authentication, durable workflow recovery, distributed workers, Docker/CI or deployment was added.

## Files and changes

### Existing Phase 4 implementation reviewed and preserved

- [mcp_client.py](backend/app/integrations/mcp_client.py), [mcp_server.py](backend/app/integrations/mcp_server.py), [mcp_contract.py](backend/app/integrations/mcp_contract.py), [tools API](backend/app/api/tools.py).
- Existing wiring in [incident service](backend/app/services/incidents.py), [workflow graph](backend/app/workflows/incident.py), [agents](backend/app/agents/), [Gemini adapter](backend/app/integrations/gemini.py) and [application factory](backend/app/main.py).
- [ToolPanel.jsx](frontend/src/components/ToolPanel.jsx), [tool API client](frontend/src/api/tools.js), [ToolPanel.test.jsx](frontend/src/components/ToolPanel.test.jsx).

### Modified during Phase 4 finalization

- [requirements.lock.txt](requirements.lock.txt): synchronized installed dependencies, including MCP 1.30.0, SSE support and JWT dependencies; no runtime dependency upgrades.
- [test_mcp.py](backend/tests/test_mcp.py): three additional meaningful acceptance/security tests. Earlier SIM117 lint correction retained.
- [smoke_workflows.py](scripts/smoke_workflows.py): MCP discovery/history assertions, stale/pre-start/duplicate approval checks, no premature writes, action-changing replanning and longer bounded HTTP timeout for real subprocess work.
- [gemini_mcp_workflow_smoke.py](scripts/gemini_mcp_workflow_smoke.py): stronger success assertions and sanitized HTTP failure status; same one-incident/five-request/no-retry bound.
- [App.jsx](frontend/src/App.jsx): removed stale claim that MCP remains future work.
- Version metadata: [pyproject.toml](pyproject.toml), [main.py](backend/app/main.py), [health.py](backend/app/api/health.py), [test_health.py](backend/tests/test_health.py), [package.json](frontend/package.json), [package-lock.json](frontend/package-lock.json).
- Documentation: this report, [PROJECT_PLAN.md](PROJECT_PLAN.md), [README.md](README.md), [AGENTS.md](AGENTS.md), [ARCHITECTURE.md](docs/ARCHITECTURE.md).
- No agents or tools were recreated. Generated caches, model weights, test storage, SQLite files and builds are ignored local artifacts, not source deliverables.

## Installed stack and dependency reproducibility

The existing Python **3.13.0** root virtual environment was retained. Direct installed dependencies: FastAPI **0.168.1**, Uvicorn **0.57.0**, pydantic-settings **2.16.4**, LangGraph **1.3.3**, LangChain **1.7.0**, langchain-google-genai **4.6.0**, ChromaDB **1.5.9**, MCP **1.30.0**. Relevant MCP dependencies include AnyIO **4.16.0**, httpx **0.29.0**, httpx-sse **0.4.3**, sse-starlette **4.0.1**, PyJWT **2.15.1**, Starlette **1.10.0**, Pydantic **2.14.4**. Pytest **9.2.0**, Ruff **0.17.7**; Vite **7.3.8**, Vitest **5.1.2**.

The lock records installed third-party packages and excludes the editable application and package-management tooling. The editable application was refreshed successfully to 0.4.0. An initial offline editable-metadata refresh failed because setuptools was absent from the runtime environment; the normal isolated build succeeded without replacing the environment or upgrading runtime dependencies. The dependency cache was directed to `.data/pip-cache`; despite setting TEMP/TMP to `.data`, the host routed pip's ephemeral wheel cache to its managed sandbox temporary directory. No credential or source files were copied there. A clean-machine reinstall was not performed; installed consistency and runtime checks are distinct from that claim.

## Run and validate

From the repository root, dependency restore:

```powershell
& .\.venv\Scripts\python.exe -m pip install --cache-dir .data/pip-cache -r requirements.lock.txt
& .\.venv\Scripts\python.exe -m pip install --cache-dir .data/pip-cache --no-deps -e .
cd frontend
npm.cmd ci --cache .npm-cache
cd ..
```

Backend terminal, explicitly mock for acceptance testing (does not modify the root environment file):

```powershell
$env:OPSPILOT_LLM_PROVIDER='deterministic_mock'
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Frontend terminal:

```powershell
cd frontend
npm.cmd run dev -- --strictPort
```

Dashboard: http://127.0.0.1:5173; API docs: http://127.0.0.1:8000/docs. Load bundled runbooks, start an incident, review and approve/reject the current plan; refresh the tool registry/history after workflow actions. Stop servers with Ctrl+C.

At handoff, both loopback servers are running and the backend is explicitly in mock mode. The backend was restarted to load 0.4.0 after HTTP acceptance checks, so earlier process-local incident/tool history was cleared as designed; persisted runbooks, episodes and execution reservations remain.

```powershell
& .\.venv\Scripts\python.exe -m pytest -q
& .\.venv\Scripts\python.exe -m ruff check backend scripts
& .\.venv\Scripts\python.exe -m pip check
cd frontend
npm.cmd test
npm.cmd run build
cd ..
& .\.venv\Scripts\python.exe scripts/knowledge_smoke.py
& .\.venv\Scripts\python.exe scripts/smoke_workflows.py
& .\.venv\Scripts\python.exe scripts/memory_smoke.py
```

HTTP scripts require both servers in mock mode and create ten simulated incidents in total. The existing live smoke is separate, opt-in and never part of pytest; its unsuccessful result is recorded above. First embedding use can download a free local model; cached use is local.

## Repository hygiene and remaining limitations

- Git ignore checks passed for `.env`, environment variants, `.venv`, `.data` (including models and SQLite), Python bytecode/egg-info, node_modules, frontend dist and npm/test/lint caches. `.env.example` remains available as a source template.
- `git ls-files` returned no tracked files; the repository currently contains **101 untracked source/configuration files**. This is a local workspace, not a committed release. No commit, push, remote operation or deployment was performed.
- Root credentials were not printed, logged, overwritten or committed. No paid billing, model substitution, system execution-policy change or real infrastructure operation occurred.
- VS Code server tasks could not run; direct loopback terminal launches worked. Sandbox startup failures required approved commands outside the sandbox.
- Remaining Phase 4 verification limitation: a successful explicitly authorized live Gemini end-to-end run was never established. Phase 5 did not run live Gemini by request.
- Phase 5 is accepted locally; further development is out of scope until separately authorized. Do not start Phase 6.

## Phase 5 acceptance — 2026-12-19

Phase 5 was found partially implemented in the existing frontend and was completed without recreating Phase 1–4 functionality. The enterprise dashboard shell and requested views already existed in [App.jsx](frontend/src/App.jsx), [DataViews.jsx](frontend/src/dashboard/DataViews.jsx), and [WorkflowGraph.jsx](frontend/src/dashboard/WorkflowGraph.jsx). The remaining implementation fix was an accessible label for agent graph buttons so their agent/status names are exposed to assistive technology and the regression contract.

### Implemented and verified

- Enterprise dashboard and navigation: Overview, Incident Management, Agent Orchestration, Infrastructure Monitoring, Knowledge Base, MCP Tool Registry, Human Approval Center, Reports and Analytics, and Settings all render through the existing route shell.
- Incident management: inventory search and filters, scenario/provider/status controls, simulated incident creation, workflow evidence and plan comparison remain connected to the existing backend APIs.
- Agent visualization: eight agents, approval checkpoint, conditional replan/rejection edges, history/tool-call inspector, and accessible node labels.
- Infrastructure monitoring: clearly labeled simulated CPU, memory, disk and service-health snapshots; no host telemetry claim.
- Approval center: exact-plan, version-bound approval messaging and existing approval controls.
- Knowledge base, MCP registry, analytics and settings: existing RAG/memory, MCP discovery/history, outcome metrics and read-only provider/preferences panels are surfaced with truthful empty/error states.
- Version metadata synchronized to **0.5.0** in runtime health, Python package metadata, frontend package metadata, tests and documentation. Generated `backend/opspilot_ai.egg-info` remains ignored/generated.

### Phase 5 validation

| Check | Result |
| --- | --- |
| Backend regression suite | **58 passed in 43.68 seconds** |
| Frontend regression suite | **39 passed, 7 test files** |
| Frontend production build | **Passed**, Vite 7.3.8, 42 modules transformed |
| Direct health endpoint | **Passed**, loopback endpoint returned `status: ok`, `version: 0.5.0`, `mode: simulated` after backend restart |
| Browser route verification | **Passed for available shared browser tab**: all nine navigation routes rendered; health strip, incident filters/create form, agent route, simulated monitoring, MCP registry, approval empty state, reports and settings were inspected |
| Browser runtime discovery | Runtime-selected browser reported no browser available; shared in-app tab remained usable for route checks |
| Live Gemini / billing | **Not run**, per request |

The backend was restarted after the version bump and the direct health response reported `0.5.0`. No live Gemini request, paid billing, real infrastructure operation, Phase 6 work, authentication, durable PostgreSQL persistence or deployment was added.

### Remaining limitations

- Incidents, workflow checkpoints and tool history remain process-local; backend restart loses active incident views.
- Infrastructure charts are simulator snapshots, not host telemetry or time-series monitoring.
- Authentication, approver identity, durable audit controls and production deployment remain out of scope.
- Browser visual screenshot comparison was not available from the runtime-selected browser; accessible route snapshots were verified in the shared tab.
- Historical Phase 4 live-Gemini timeout/provider-availability limitation remains historical evidence only; Phase 5 deliberately made no live request.

## Phase 6 implementation status — 2026-12-20

Phase 6 was explicitly authorized and implementation has started on top of the verified Phase 1–5 code. Existing agents, MCP contracts, Chroma retrieval, simulator safety boundaries and frontend enterprise pages were preserved. Version remains **0.5.0** because the requested `0.6.0` bump is allowed only after PostgreSQL-backed acceptance passes.

### PostgreSQL availability and blocker

- Local Windows inspection found no `postgresql*` service and no `psql` executable.
- No administrator installation or external service setup was performed. No credentials were created or exposed.
- The free local setup required for acceptance is: install PostgreSQL 16/17 for Windows from the official PostgreSQL installer, keep the default loopback-only service, create a local database/user, and set the ignored root `.env` values:

```text
OPSPILOT_PERSISTENCE_BACKEND=postgresql
DATABASE_URL=postgresql://opspilot:<local-password>@127.0.0.1:5432/opspilot
```

Then run `& .\\.venv\\Scripts\\python.exe -m alembic -c alembic.ini upgrade head`. The installer/service/database setup requires user/admin action outside this workspace; it is not claimed complete here. Until then, keep `OPSPILOT_PERSISTENCE_BACKEND=memory` for mock tests.

### Implemented Phase 6 files and behavior

- [models.py](backend/app/repositories/models.py): SQLAlchemy relational models for incidents, agent executions, remediation plans, approval decisions, tool executions, simulated infrastructure snapshots, audit events, verified episodes, provider token usage and workflow metadata.
- [postgres.py](backend/app/repositories/postgres.py): pooled transactional PostgreSQL incident projection with bounded list queries and related execution/history rows.
- [0001_phase6_persistence.py](backend/migrations/versions/0001_phase6_persistence.py), [env.py](backend/migrations/env.py), [alembic.ini](alembic.ini): idempotent Alembic schema path. Existing `.data` SQLite files are not deleted or automatically migrated.
- [main.py](backend/app/main.py) and [config.py](backend/app/core/config.py): opt-in PostgreSQL mode, pool settings, metric retention and heartbeat settings; configured database failures raise instead of silently falling back to memory.
- [workflows/incident.py](backend/app/workflows/incident.py): accepts the official PostgreSQL LangGraph checkpointer when PostgreSQL mode is enabled; memory checkpointer remains the explicit default.
- [events.py](backend/app/services/events.py), [incidents.py](backend/app/api/incidents.py): bounded incident-scoped SSE event hub, event IDs, heartbeats, `Last-Event-ID` replay and recovery snapshots.
- [events.js](frontend/src/api/events.js), [useIncidents.js](frontend/src/hooks/useIncidents.js), [App.jsx](frontend/src/App.jsx): selected-incident SSE, deduplication, reconnect/unavailable indicators and live incident snapshot updates. jsdom safely feature-detects missing `EventSource`.
- Documentation/configuration: [AGENTS.md](AGENTS.md), [PROJECT_PLAN.md](PROJECT_PLAN.md), [README.md](README.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [.env.example](.env.example), [pyproject.toml](pyproject.toml), [requirements.lock.txt](requirements.lock.txt).

### Phase 6 validation completed without PostgreSQL

| Check | Result |
| --- | --- |
| Existing backend regression suite | **58 passed in 62.72 seconds** after Phase 6 changes |
| New Phase 6 unit tests | **4 passed, 1 skipped**; schema domains, incident-scoped replay, subscription delivery and explicit PostgreSQL mode tested |
| Existing frontend regression suite | **39 passed, 7 test files** after EventSource feature detection |
| Frontend production build | **Passed**, 43 modules transformed |
| Ruff | **Passed** for `backend scripts` |
| pip consistency | **No broken requirements found** after Phase 6 dependency installation |
| PostgreSQL migrations/integration | **Blocked/unavailable**: no local PostgreSQL service or `psql` |
| Durable restart recovery/concurrent approvals/rollback/duplicate remediation across PostgreSQL restarts | **Not verified** because PostgreSQL is unavailable |
| SSE browser end-to-end/reconnect/replay | Shared dashboard smoke passed with API `0.5.0`, mock mode and `SSE idle` on overview; PostgreSQL-backed workflow/reconnect/replay remains unverified |
| Live Gemini / billing | **Not run**, per request |

### Remaining Phase 6 acceptance work

1. User provisions local PostgreSQL and supplies no secret to chat; only the ignored `.env` needs the local `DATABASE_URL`.
2. Run `alembic upgrade head` and add/run isolated PostgreSQL integration tests for migration, rollback, persistence, pending approval resume, restart recovery, concurrent approval locking and duplicate remediation protection.
3. Exercise SSE with actual backend events, reconnect and missed-event recovery, then run full mock HTTP workflows, RAG/MCP smoke, browser verification, Ruff, `pip check`, frontend tests and build.
4. Only if all checks pass, update runtime/package metadata and documentation to **0.6.0**. Do not start Phase 7.

## Phase 7 implementation — 2026-12-25

Implemented security, authentication, Docker packaging and CI configuration on top of the accepted Phase 6 baseline. Version remains **0.6.0** because acceptance is blocked; the requested 0.7.0 bump is deferred.

### Completed

- Added HttpOnly-cookie and bearer-compatible JWT authentication with scrypt password hashing, short-lived access tokens, rotating seven-day refresh tokens, revocation, logout, current-user, and token-gated one-time initial setup. Auth data and audit events persist in `.data/auth.sqlite3`; no credentials were printed or changed.
- Added Admin/Operator/Viewer RBAC across incident, approval, knowledge, tool, and SSE endpoints. Approval audit entries associate the decision with the authenticated user. Authentication attempts are rate-limited and validation/errors are sanitized.
- Added configurable CORS credentials, security headers, deterministic liveness/readiness endpoints, and retained exact-plan/version approval and duplicate-execution behavior.
- Added frontend sign-in/sign-out and role-aware authenticated workspace identity. Existing SSE uses authenticated cookies, preserving replay/reconnect/snapshot behavior without URL tokens.
- Added non-root backend/frontend Dockerfiles, Compose PostgreSQL and persistent volumes, health checks, startup dependency, `.dockerignore`, and a GitHub Actions workflow covering backend lint/tests/pip check, PostgreSQL service, frontend tests/build, Gitleaks and npm audit.
- Added focused auth service tests in `backend/tests/test_auth.py`.

### Verification and limitations

| Check | Result |
| --- | --- |
| Frontend tests | **45 passed**, 9 files |
| Frontend production build | **Passed**, 45 modules |
| Backend syntax compilation | **Passed** using available Python 3.14 executable; this is not the required project `.venv` validation |
| Backend focused/full pytest, Ruff, pip check | **Blocked**: required `.venv/Scripts/python.exe` points to inaccessible `C:\Users\user\AppData\Local\Programs\Python\Python313\python.exe`; fallback Python has no pytest/Ruff and was not used as project validation |
| Docker Compose/container validation | **Blocked/unavailable**: Docker CLI/engine is not installed or available |
| Live Gemini, deployment, GitHub push | Not run, per Phase 7 restrictions |

Acceptance remains **blocked**, so this status records implementation and version metadata but does not claim full Phase 7 acceptance. Restore the existing root Python 3.13 environment and Docker, then run the mandated backend regression/PostgreSQL, Ruff, pip check and Compose validation before declaring acceptance.

## Historical evidence

These results are preserved as historical records, not today's live success: 2026-12-17 had 46 backend/20 frontend passing tests; the earlier 2026-12-18 audit had 55 backend/22 frontend passing tests before the three new MCP tests. On 2026-12-15, two minimal live Gemini checks (connectivity and structured diagnosis) reported 275 tokens total. Neither established a complete live MCP workflow. Phase 1 history remains in [VERIFICATION.md](docs/VERIFICATION.md).
