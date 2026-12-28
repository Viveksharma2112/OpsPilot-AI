import asyncio
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import httpx
import pytest
from app.agents.execution import execution
from app.core.logging import JsonFormatter
from app.integrations.providers import DeterministicMockProvider, create_provider
from app.integrations.simulator import SCENARIOS, healthy, observe, remediate
from app.main import create_app
from app.schemas.incident import ApprovalDecision, CreateIncident
from app.services.incidents import IncidentService, WorkflowError


def create(service, scenario="high_cpu", failures=0, limit=3):
    return service.create(CreateIncident(title="Sample incident", scenario=scenario,
                                         simulated_failures=failures, max_attempts=limit))


def decide(service, state, approved=True):
    return service.decide(state["id"], ApprovalDecision(approved=approved,
                                                       plan_version=state["plan_version"]))


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_each_scenario_pauses_then_resolves(scenario):
    service = IncidentService()
    incident = create(service, scenario)
    state = service.start(incident["id"])
    assert state["status"] == "awaiting_approval"
    assert state["attempts"] == 0
    assert state["observation"] == observe(scenario)
    assert len(state["tasks"]) == 7
    snapshot = service.graph.get_state({"configurable": {"thread_id": incident["id"]}})
    assert snapshot.tasks[0].interrupts  # Actual LangGraph checkpoint, not just a status flag.
    state = decide(service, state)
    assert state["status"] == "resolved"
    assert state["attempts"] == 1
    assert healthy(scenario, state["observation"])
    assert {entry["agent"] for entry in state["history"]} >= {
        "supervisor", "monitoring", "diagnosis", "planning", "execution", "verification", "reporting"
    }
    assert [entry["sequence"] for entry in state["history"]] == list(
        range(1, len(state["history"]) + 1)
    )
    assert sum(entry["agent"] == "approval" for entry in state["history"]) == 1
    assert "Deterministic mock" in state["report"]


def test_reflection_replans_and_requires_new_approval():
    service = IncidentService()
    state = service.start(create(service, failures=1)["id"])
    first_action = state["plan"][1]["action"]
    state = decide(service, state)
    assert state["status"] == "awaiting_approval"
    assert state["plan_version"] == 2
    assert state["attempts"] == 1
    assert state["plan"][1]["action"] != first_action
    assert "ineffective" in state["reflection"]
    assert state["approved_version"] is None
    with pytest.raises(WorkflowError) as error:
        service.decide(state["id"], ApprovalDecision(approved=True, plan_version=1))
    assert error.value.code == 409
    assert service.get(state["id"])["attempts"] == 1
    state = decide(service, state)
    assert state["status"] == "resolved"
    assert state["attempts"] == 2


@pytest.mark.parametrize("limit", [1, 2, 3])
def test_retry_budget_is_bounded(limit):
    service = IncidentService()
    state = service.start(create(service, failures=3, limit=limit)["id"])
    for _ in range(limit):
        state = decide(service, state)
    assert state["status"] == "exhausted"
    assert state["attempts"] == limit
    assert not state["verification_passed"]
    with pytest.raises(WorkflowError) as error:
        decide(service, state)
    assert error.value.code == 409


@pytest.mark.parametrize("after_failure", [False, True])
def test_rejection_never_runs_the_pending_plan(after_failure):
    service = IncidentService()
    state = service.start(create(service, failures=1)["id"])
    if after_failure:
        state = decide(service, state)
    before = state["observation"]
    attempts = state["attempts"]
    state = decide(service, state, False)
    assert state["status"] == "rejected"
    assert state["attempts"] == attempts
    assert state["observation"] == before
    assert state["approved_version"] is None
    assert "rejected" in state["report"]


def test_incidents_and_returned_snapshots_are_isolated():
    service = IncidentService()
    first, second = create(service), create(service, "disk_exhaustion")
    state = service.start(first["id"])
    state["plan"].clear()
    assert service.get(first["id"])["plan"]
    assert service.get(second["id"])["status"] == "created"


def test_duplicate_concurrent_approvals_cannot_double_execute():
    service = IncidentService()
    state = service.start(create(service)["id"])

    def approve():
        try:
            return decide(service, state)["status"]
        except WorkflowError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: approve(), range(2)))
    assert sorted(map(str, results)) == ["409", "resolved"]
    assert service.get(state["id"])["attempts"] == 1


def test_execution_fails_closed_without_approval_or_with_unsafe_action():
    service = IncidentService()
    state = service.start(create(service)["id"])
    with pytest.raises(ValueError, match="not been approved"):
        execution(state)
    with pytest.raises(ValueError, match="allowlisted"):
        remediate("high_cpu", observe("high_cpu"), [
            {"action": "capture_snapshot", "description": "snapshot"},
            {"action": "powershell Remove-Item", "description": "unsafe"},
        ], True)


def test_provider_is_deterministic_and_remote_providers_are_disabled():
    provider = DeterministicMockProvider()
    observation = observe("high_cpu")
    assert provider.diagnose("high_cpu", observation) == provider.diagnose("high_cpu", observation)
    for name in ["gemini", "groq", "ollama"]:
        with pytest.raises(ValueError, match="disabled"):
            create_provider(name)


def test_provider_failure_is_sanitized_and_terminal():
    class BrokenProvider(DeterministicMockProvider):
        def diagnose(self, scenario, observation):
            raise RuntimeError("private credential detail")

    service = IncidentService(BrokenProvider())
    incident = create(service)
    with pytest.raises(WorkflowError) as error:
        service.start(incident["id"])
    assert error.value.code == 500
    state = service.get(incident["id"])
    assert state["status"] == "failed"
    assert state["attempts"] == 0
    assert "private credential" not in json.dumps(state)
    assert state["history"][-1]["status"] == "failed"


def test_capacity_is_bounded():
    service = IncidentService()
    service.repository.capacity = 1
    create(service)
    with pytest.raises(WorkflowError) as error:
        create(service)
    assert error.value.code == 503


def test_structured_log_format():
    record = logging.LogRecord("opspilot", logging.INFO, "", 0, "agent_event", (), None)
    record.incident_id = "sample-id"
    record.agent = "supervisor"
    data = json.loads(JsonFormatter().format(record))
    assert data["incident_id"] == "sample-id"
    assert data["agent"] == "supervisor"
    assert data["timestamp"]


def test_api_lifecycle_validation_conflicts_and_history():
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app()),
                                    base_url="http://test") as client:
            setup = await client.post("/api/v1/auth/setup", json={
                "username": "admin", "password": "correct horse battery",
                "role": "Admin", "setup_token": "test-setup-token-123456",
            })
            assert setup.status_code == 201
            login = await client.post("/api/v1/auth/login", json={
                "username": "admin", "password": "correct horse battery",
            })
            assert login.status_code == 200
            prefix = "/api/v1/incidents"
            invalid = await client.post(prefix, json={"title": "x", "scenario": "arbitrary"})
            assert invalid.status_code == 422
            for payload in [{"max_attempts": 4}, {"simulated_failures": -1},
                            {"command": "rm -rf"}, {"max_attempts": True}]:
                response = await client.post(prefix, json={
                    "title": "Test incident", "scenario": "high_cpu", **payload,
                })
                assert response.status_code == 422
            missing = await client.get(f"{prefix}/{uuid4()}")
            assert missing.status_code == 404
            assert (await client.get(f"{prefix}/invalid-id")).status_code == 422
            created = await client.post(prefix, json={"title": "Test incident", "scenario": "high_cpu"})
            assert created.status_code == 201
            incident_id = created.json()["incident"]["id"]
            path = f"{prefix}/{incident_id}"
            assert (await client.post(f"{path}/approval", json={
                "approved": True, "plan_version": 1,
            })).status_code == 409
            assert (await client.post(f"{path}/start")).json()["incident"]["status"] == "awaiting_approval"
            assert (await client.post(f"{path}/start")).status_code == 409
            assert (await client.post(f"{path}/approval", json={
                "approved": "true", "plan_version": 1,
            })).status_code == 422
            result = await client.post(f"{path}/approval", json={"approved": True, "plan_version": 1})
            assert result.status_code == 200
            assert result.json()["incident"]["status"] == "resolved"
            assert (await client.get(path)).json() == result.json()
            assert len((await client.get(prefix)).json()) == 1
            history = (await client.get(f"{path}/history")).json()
            assert history[-1]["agent"] == "reporting"
            cors = await client.options(prefix, headers={
                "Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST",
            })
            assert cors.status_code == 200
    asyncio.run(run())
