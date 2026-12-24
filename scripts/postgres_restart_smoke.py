"""Two-stage PostgreSQL HTTP restart acceptance; mock reasoning and normal approval only."""
import argparse
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import httpx
from app.core.config import Settings
from app.repositories.models import ApprovalDecisionModel, WorkflowExecutionModel
from app.repositories.postgres import PostgresIncidentRepository
from sqlalchemy import select


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["prepare", "watch", "verify"])
    args = parser.parse_args()
    settings = Settings()
    marker = settings.data_dir / "phase6_restart_smoke.json"
    with httpx.Client(base_url="http://127.0.0.1:5173/api/v1", timeout=90) as client:
        runtime = client.get("/runtime")
        runtime.raise_for_status()
        assert runtime.json()["mode"] == "deterministic_mock", "Requires mock reasoning"
        assert runtime.json()["persistence_backend"] == "postgresql", "Requires PostgreSQL"
        if args.stage == "prepare":
            response = client.post("/incidents", json={"title": "PostgreSQL restart acceptance",
                                                      "scenario": "high_cpu"})
            response.raise_for_status()
            key = response.json()["incident"]["id"]
            response = client.post(f"/incidents/{key}/start")
            response.raise_for_status()
            state = response.json()["incident"]
            assert state["status"] == "awaiting_approval" and state["attempts"] == 0
            with client.stream("GET", f"/incidents/{key}/events") as stream:
                stream.raise_for_status()
                cursor = next(line[4:] for line in stream.iter_lines() if line.startswith("id: "))
            marker.write_text(json.dumps({"id": key, "plan": state["plan"],
                                          "plan_version": state["plan_version"], "cursor": cursor}))
            print("PASS pending approval and SSE cursor saved; restart backend before verify")
            return
        saved = json.loads(marker.read_text())
        key = saved["id"]
        if args.stage == "watch":
            try:
                with client.stream("GET", f"/incidents/{key}/events", timeout=45) as stream:
                    stream.raise_for_status()
                    lines = stream.iter_lines()
                    for line in lines:
                        if line.startswith("data: "):
                            print("WATCHING active SSE; stop backend now", flush=True)
                            break
                    for _ in lines:
                        pass
            except (httpx.RemoteProtocolError, httpx.ReadError):
                pass  # Expected: upstream failure must promptly close the browser-facing stream.
            print("PASS active proxied SSE closed on backend stop; EventSource can reconnect")
            return
        response = client.get(f"/incidents/{key}")
        response.raise_for_status()
        state = response.json()["incident"]
        assert state["status"] == "awaiting_approval" and state["attempts"] == 0
        assert state["plan"] == saved["plan"] and state["plan_version"] == saved["plan_version"]
        inventory = client.get("/incidents")
        inventory.raise_for_status()
        assert any(row["incident"]["id"] == key for row in inventory.json())
        with client.stream("GET", f"/incidents/{key}/events",
                           headers={"Last-Event-ID": saved["cursor"]}) as stream:
            stream.raise_for_status()
            data = next(json.loads(line[6:]) for line in stream.iter_lines()
                        if line.startswith("data: "))
            assert data["type"] == "recovery.snapshot"
            assert data["payload"]["incident"]["status"] == "awaiting_approval"

        def approve():
            return client.post(f"/incidents/{key}/approval", json={
                "approved": True, "plan_version": saved["plan_version"]})

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda _: approve(), range(2)))
        assert sorted(response.status_code for response in responses) == [200, 409]
        state = client.get(f"/incidents/{key}").json()["incident"]
        assert state["status"] == "resolved" and state["attempts"] == 1
        assert approve().status_code == 409
        with sqlite3.connect(settings.data_dir / "mcp_executions.sqlite3") as connection:
            count = connection.execute("SELECT count(*) FROM executions WHERE incident = ?",
                                       (key,)).fetchone()[0]
            assert count == 1
        repository = PostgresIncidentRepository(settings.database_url)
        try:
            with repository.session_factory() as session:
                approvals = list(session.scalars(select(ApprovalDecisionModel).where(
                    ApprovalDecisionModel.incident_id == key)))
                assert len(approvals) == 1
                workflow = session.get(WorkflowExecutionModel, key)
                assert workflow.state == "resolved" and 0 < workflow.tool_calls <= 24
        finally:
            repository.engine.dispose()
    print("PASS actual backend restart, pending plan recovery, SSE restart snapshot,")
    print("PASS concurrent HTTP approvals 200/409, one ledger reservation, durable budget/projections")


if __name__ == "__main__":
    main()
