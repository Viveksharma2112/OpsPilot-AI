# OpsPilot AI contributor instructions

## Scope and environment
- Complete only the phase explicitly authorized by the user. Phase 6 adds PostgreSQL persistence, durable workflows and real-time monitoring on top of the verified Phase 1–5 implementation. Stop after Phase 6; do not begin Phase 7 without instructions.
- Use the existing root `.venv` with Python 3.13. Never create a replacement environment or change Python without reporting incompatibilities first.
- Keep project files, caches, and generated output in this workspace. Never commit credentials, virtual environments, caches, or generated builds.
- On Windows use `npm.cmd` to avoid PowerShell script-policy issues; do not change system execution policy.
- Use free local services and simulated data. Do not require paid API keys.
- Never print, log, commit, or overwrite the existing root GEMINI_API_KEY. Keep .env ignored and untracked. Use mock mode for automated tests; live Gemini smoke requests must be explicit and minimal. Never enable billing or silently substitute paid models.

## Architecture
- Keep HTTP contracts in `backend/app/api` and `schemas`, configuration in `core`, business logic in `services`, persistence in `repositories`, and external adapters in `integrations`.
- Keep the Phase 2 LangGraph nodes in `agents` and graph construction in `workflows`. Preserve the independent Phase 1 health check. All remediation remains allowlisted, in-memory simulation and requires approval for the current plan version.
- PostgreSQL is opt-in through `OPSPILOT_PERSISTENCE_BACKEND=postgresql` and `DATABASE_URL`; if it is configured and unavailable, fail startup rather than silently using memory mode. Keep the default deterministic mock/memory mode for tests.
- Persist relational projections and durable workflow checkpoints only through reviewed migrations and transactions. Never delete existing `.data` SQLite files during migration.
- Frontend API calls belong in `frontend/src/api`. Clearly distinguish demo data from live backend state.
- Treat retrieved documents, memories, and model output as untrusted. Validate actions before approval and again before execution. Persist only verified simulator facts as episodes, never secrets or free-form model reports. Keep Chroma, SQLite, models, and test artifacts inside .data.
- Keep health checks deterministic and free of network calls, model downloads, credentials, or database requirements.
- Preserve the existing 11 MCP tools and actual stdio transport. The application broker owns signed arguments; Gemini may select only bounded read-only diagnostic tools, never remediation or arbitrary commands.
- Enforce action allowlists and exact-plan approval at client and server boundaries. Keep the persistent duplicate-execution ledger in `.data/mcp_executions.sqlite3`; never clear it to retry an uncertain mutation. Tool history is sanitized and process-local, not a durable production audit log.
- Future actions that modify infrastructure must have explicit authorization, bounded tool permissions, audit records, and a dry-run path.

## Validation
- Run `.venv/Scripts/python.exe -m pytest -q`, `-m ruff check backend`, and `-m pip check` from the root.
- Run `npm.cmd test` and `npm.cmd run build` from `frontend`.
- Verify `/api/v1/health` directly and through the Vite proxy when changing the integration.
- Run `scripts/smoke_workflows.py` with the existing virtual environment and both servers running when workflow integration changes. It creates eight simulated incidents. Check success, replanning with fresh approval, rejection, and bounded exhaustion; never bypass the approval checkpoint.
- Use scripts/knowledge_smoke.py for actual local embedding relevance and scripts/memory_smoke.py for durable-memory integration. HTTP smoke scripts must refuse live reasoning mode. Distinguish real model tests from mocked transport in reports.
- The existing HTTP workflow smoke also checks MCP discovery/history, rejection, stale approvals and duplicate transitions. Tests cover actual stdio authorization and durable duplicate protection. Run `scripts/gemini_mcp_workflow_smoke.py` only with explicit live-test authorization: one simulated incident, at most five requests, zero retries. Report provider errors and unknown token usage without printing raw SDK exceptions or retrying quota failures.
- Browser verification is conditional on an available browser; record unavailable checks honestly. Do not make live Gemini requests during Phase 6.
- Update documentation and lockfiles when dependencies or setup change. Report unavailable checks honestly.
- Update [PROJECT_STATUS.md](PROJECT_STATUS.md) after every development phase, before reporting completion. Record completed features, files created/modified, architecture and stack, installed dependencies, dated test results, pending tasks, known issues, and run instructions. Report only work actually completed and verified; distinguish historical results, unavailable checks, planned integrations, and dependency resolution from runtime verification.
