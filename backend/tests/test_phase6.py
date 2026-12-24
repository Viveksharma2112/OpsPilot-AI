import asyncio

import pytest
from app.core.config import Settings
from app.main import make_postgres
from app.repositories.models import Base
from app.services.events import EventHub


def test_phase6_schema_contains_relational_domains():
    expected = {
        "incidents", "agent_executions", "remediation_plans", "approval_decisions",
        "tool_executions", "infrastructure_metric_snapshots", "audit_events",
        "verified_episodes", "provider_token_usage", "workflow_executions",
    }
    assert expected.issubset(Base.metadata.tables)


def test_event_hub_is_incident_scoped_and_replays_from_event_id():
    hub = EventHub(limit=3)
    first = hub.publish("incident-a", "workflow.updated", {"status": "running"})
    hub.publish("incident-b", "workflow.updated", {"status": "running"})
    hub.publish("incident-a", "workflow.completed", {"status": "resolved"})
    assert [item["type"] for item in hub.replay("incident-a", int(first["id"]))] == ["workflow.completed"]
    assert hub.replay("incident-b", 0)[0]["incident_id"] == "incident-b"


def test_event_hub_subscription_receives_actual_event():
    async def scenario():
        hub = EventHub()
        stream = hub.subscribe("incident-a")
        task = asyncio.create_task(stream.__anext__())
        await asyncio.sleep(0)
        hub.publish("incident-a", "agent.execution", {"agent": "monitoring"})
        result = await asyncio.wait_for(task, timeout=1)
        await stream.aclose()
        return result

    result = asyncio.run(scenario())
    assert result["type"] == "agent.execution"


def test_postgres_mode_is_explicit_and_does_not_silently_fallback():
    settings = Settings(_env_file=None, persistence_backend="postgresql", DATABASE_URL=None)
    assert settings.persistence_backend == "postgresql"
    assert settings.database_url is None
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        make_postgres(settings)


def test_replay_is_bounded_and_payloads_are_immutable():
    hub = EventHub(limit=2)
    payload = {"status": "pending"}
    first = hub.publish("a", "update", payload)
    payload["status"] = "changed"
    assert hub.replay("a")[0]["payload"]["status"] == "pending"
    hub.publish("a", "update", {})
    hub.publish("a", "update", {})
    assert len(hub.replay("a")) == 2
    assert not hub.retained("a", int(first["id"]))
    assert EventHub().cursor() > int(first["id"])
