"""Opt-in real PostgreSQL tests. Each case owns a randomly named, disposable schema."""
import json
import os
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from app.core.config import Settings
from app.core.database import psycopg_url, sqlalchemy_url
from app.integrations.gemini import ProviderError
from app.integrations.mcp_client import MCPClient
from app.repositories.legacy_import import import_legacy
from app.repositories.models import (
    ApprovalDecisionModel,
    InfrastructureMetricSnapshotModel,
    LegacyExecutionReservationModel,
    ProviderTokenUsageModel,
    VerifiedEpisodeModel,
    WorkflowExecutionModel,
)
from app.repositories.postgres import PostgresIncidentRepository
from app.schemas.incident import ApprovalDecision, CreateIncident
from app.services.incidents import IncidentService, WorkflowError
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

pytestmark = pytest.mark.skipif(os.getenv("OPSPILOT_TEST_POSTGRES") != "1",
                                reason="Set OPSPILOT_TEST_POSTGRES=1 for isolated local DB tests")


@pytest.fixture
def pg(tmp_path):
    raw = Settings().database_url
    if not raw:
        pytest.fail("PostgreSQL test URL is not configured", pytrace=False)
    url = sqlalchemy_url(raw)
    if url.host not in {"localhost", "127.0.0.1", "::1"}:
        pytest.fail("PostgreSQL acceptance requires a loopback database", pytrace=False)
    engine = create_engine(url, hide_parameters=True, connect_args={"connect_timeout": 5})
    schema = "phase6_test_" + uuid4().hex
    stack = ExitStack()
    created = False
    try:
        try:
            with engine.begin() as connection:
                connection.execute(text(f'CREATE SCHEMA "{schema}"'))
            created = True
        except SQLAlchemyError:
            pytest.fail("Local PostgreSQL connection/schema creation failed", pytrace=False)
        test_url = url.update_query_dict({"options": f"-csearch_path={schema}"}).render_as_string(
            hide_password=False)
        config = Config("alembic.ini")
        config.set_main_option("sqlalchemy.url", test_url.replace("%", "%%"))
        command.upgrade(config, "head")

        def service(tools=False):
            repository = PostgresIncidentRepository(test_url)
            stack.callback(repository.engine.dispose)
            saver = stack.enter_context(PostgresSaver.from_conn_string(psycopg_url(test_url)))
            return IncidentService(repository=repository, checkpointer=saver,
                                   tools=MCPClient(tmp_path) if tools else None)

        yield service, config, test_url
    finally:
        stack.close()
        if created:
            with engine.begin() as connection:
                connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        engine.dispose()


def pending(service):
    return service.start(service.create(CreateIncident(title="PostgreSQL acceptance",
                                                       scenario="high_cpu"))["id"])


def approve(service, state):
    return service.decide(state["id"], ApprovalDecision(approved=True,
                                                       plan_version=state["plan_version"]))


def test_migrations_idempotence_rollback_and_transaction(pg):
    factory, config, _ = pg
    command.upgrade(config, "head")
    command.downgrade(config, "0001_phase6")
    command.upgrade(config, "head")
    service = factory()
    state = service.create(CreateIncident(title="Rollback", scenario="high_cpu"))
    broken = dict(state, title=None)
    with pytest.raises(IntegrityError):
        service.repository.save(broken)
    assert service.get(state["id"])["title"] == "Rollback"


def test_pending_checkpoint_survives_actual_process_exit(pg):
    factory, _, url = pg
    code = '''
import os
from app.core.database import psycopg_url
from app.repositories.postgres import PostgresIncidentRepository
from app.services.incidents import IncidentService
from app.schemas.incident import CreateIncident
from langgraph.checkpoint.postgres import PostgresSaver
with PostgresSaver.from_conn_string(psycopg_url(os.environ["PHASE6_TEST_URL"])) as saver:
    repo = PostgresIncidentRepository(os.environ["PHASE6_TEST_URL"])
    service = IncidentService(repository=repo, checkpointer=saver)
    state = service.create(CreateIncident(title="Process restart", scenario="high_cpu"))
    service.start(state["id"])
    print(state["id"])
    repo.engine.dispose()
'''
    env = {key: value for key, value in os.environ.items() if key != "GEMINI_API_KEY"}
    env["PHASE6_TEST_URL"] = url
    result = subprocess.run([sys.executable, "-c", code], env=env,
                            capture_output=True, text=True, timeout=60, check=False)
    assert result.returncode == 0, "Checkpoint subprocess failed (output suppressed)"
    incident_id = str(__import__("uuid").UUID(result.stdout.strip()))
    service = factory()
    state = service.get(incident_id)
    assert state["status"] == "awaiting_approval" and state["attempts"] == 0
    assert service.graph.get_state({"configurable": {"thread_id": incident_id}}).tasks[0].interrupts
    assert approve(service, state)["status"] == "resolved"
    assert factory().get(incident_id)["status"] == "resolved"


def test_concurrent_approvals_across_independent_connections(pg):
    factory, _, _ = pg
    first, second = factory(), factory()
    state = pending(first)

    def attempt(service):
        try:
            return approve(service, state)["status"]
        except WorkflowError as exc:
            return str(exc.code)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, [first, second]))
    assert sorted(results) == ["409", "resolved"]
    with first.repository.session_factory() as session:
        assert session.scalar(select(func.count()).select_from(ApprovalDecisionModel)) == 1
    assert second.get(state["id"])["attempts"] == 1


def test_checkpoint_projection_reconciliation_and_uncertain_failure(pg):
    factory, _, _ = pg
    service = factory()
    state = service.create(CreateIncident(title="Projection gap", scenario="high_cpu"))
    config = {"configurable": {"thread_id": state["id"]}}
    service.graph.invoke(state, config)  # Simulate crash after checkpoint, before projection save.
    recovered = factory().get(state["id"])
    assert recovered["status"] == "awaiting_approval"
    service.graph.invoke(Command(resume={"approved": True, "plan_version": 1}), config,
                         interrupt_after=["approval"])
    recovered = factory().get(state["id"])
    assert recovered["status"] == "failed" and recovered["attempts"] == 0
    with pytest.raises(WorkflowError):
        approve(factory(), recovered)


def test_completed_checkpoint_reconciles_without_reexecution(pg):
    factory, _, _ = pg
    service = factory()
    state = pending(service)
    service.graph.invoke(Command(resume={"approved": True, "plan_version": 1}),
                         {"configurable": {"thread_id": state["id"]}})
    result = factory().get(state["id"])
    assert result["status"] == "resolved" and result["attempts"] == 1
    with pytest.raises(WorkflowError):
        approve(factory(), state)


def test_real_stdio_duplicate_ledger_and_durable_budget(pg, tmp_path):
    factory, _, _ = pg
    service = factory(tools=True)
    state = pending(service)
    result = approve(service, state)
    assert result["status"] == "resolved"
    replay = dict(state, status="running", approved_version=1)
    restarted = factory(tools=True)
    with pytest.raises(ProviderError):
        restarted.tools.call("scale_simulated_resources", replay, "execution")
    with sqlite3.connect(tmp_path / "mcp_executions.sqlite3") as connection:
        assert connection.execute("SELECT count(*) FROM executions").fetchone()[0] == 1
    with service.repository.session_factory.begin() as session:
        session.get(WorkflowExecutionModel, state["id"]).tool_calls = 24
    with pytest.raises(ProviderError, match="mcp_tool_budget_exhausted"):
        restarted.tools.call("get_server_metrics", state, "monitoring")


def test_legacy_import_is_atomic_idempotent_and_non_destructive(pg, tmp_path):
    factory, _, _ = pg
    repository = factory().repository
    path = tmp_path / "episodes.sqlite3"
    key = str(uuid4())
    facts = {"actions": ["capture_snapshot", "throttle_worker"], "attempts": 1,
             "outcome": "verified_simulated_resolution", "reasoning_mode": "deterministic_mock"}
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE episodes (id TEXT, scenario TEXT, facts TEXT, created_at TEXT)")
        connection.execute("INSERT INTO episodes VALUES (?, ?, ?, ?)",
                           (key, "high_cpu", json.dumps(facts), datetime.now(UTC).isoformat()))
    before = path.read_bytes()
    ledger = tmp_path / "mcp_executions.sqlite3"
    with sqlite3.connect(ledger) as connection:
        connection.execute("CREATE TABLE executions (incident TEXT, version INTEGER)")
        connection.execute("INSERT INTO executions VALUES (?, 1)", (key,))
    ledger_before = ledger.read_bytes()
    assert import_legacy(repository, tmp_path)["verified_episodes"] == 1
    import_legacy(repository, tmp_path, apply=True)
    import_legacy(repository, tmp_path, apply=True)
    assert path.read_bytes() == before
    assert ledger.read_bytes() == ledger_before
    with repository.session_factory() as session:
        assert session.scalar(select(func.count()).select_from(VerifiedEpisodeModel)) == 1
        assert session.scalar(select(func.count()).select_from(LegacyExecutionReservationModel)) == 1
    with sqlite3.connect(path) as connection:
        connection.execute("UPDATE episodes SET facts = ?", (json.dumps({**facts, "secret": "reject"}),))
    with pytest.raises(ValueError):
        import_legacy(repository, tmp_path, apply=True)


def test_postgres_startup_fails_closed_and_resources_close(pg):
    from app.main import make_postgres
    _, config, url = pg
    settings = Settings(_env_file=None, DATABASE_URL=url, persistence_backend="postgresql")
    repository, saver, context = make_postgres(settings)
    assert saver is not None
    context.__exit__(None, None, None)
    repository.engine.dispose()
    command.downgrade(config, "0001_phase6")
    with pytest.raises(RuntimeError, match="unavailable or unmigrated"):
        make_postgres(settings)
    unavailable = Settings(_env_file=None, persistence_backend="postgresql",
                          DATABASE_URL="postgresql://opspilot:unused@127.0.0.1:1/opspilot")
    with pytest.raises(RuntimeError, match="unavailable or unmigrated"):
        make_postgres(unavailable)


def test_metric_retention_usage_projection_and_episode_allowlist(pg):
    factory, _, _ = pg
    service = factory()
    service.repository.metric_retention = 3
    state = approve(service, pending(service))
    with service.repository.session_factory() as session:
        assert session.scalar(select(func.count()).select_from(InfrastructureMetricSnapshotModel)) == 3
        assert session.scalar(select(func.count()).select_from(ProviderTokenUsageModel)) == 1
        facts = session.scalar(select(VerifiedEpisodeModel).where(
            VerifiedEpisodeModel.incident_id == state["id"])).facts_json
        assert set(facts) == {"actions", "attempts", "outcome", "reasoning_mode"}
        assert "plan" not in facts and "report" not in facts
