"""Exercise real HTTP workflows through the frontend proxy; both servers must be running."""
import argparse

import httpx
from app.integrations.mcp_contract import READ_TOOLS, WRITE_TOOLS


def run(base_url: str, api_url: str):
    with httpx.Client(base_url=base_url, timeout=60) as client:
        runtime = client.get("/api/v1/runtime")
        runtime.raise_for_status()
        if runtime.json()["mode"] != "deterministic_mock":
            raise RuntimeError("Smoke workflows require mock mode; refusing paid/API inference")
        direct = httpx.get(f"{api_url}/api/v1/health", timeout=10)
        direct.raise_for_status()
        assert direct.json()["status"] == "ok"
        assert client.get("/api/v1/health").json()["status"] == "ok"
        assert client.get("/").status_code == 200
        registry = client.get("/api/v1/tools")
        registry.raise_for_status()
        discovered = registry.json()
        assert discovered["transport"] == "stdio"
        assert discovered["infrastructure"] == "simulated"
        assert {item["name"] for item in discovered["tools"]} == {*READ_TOOLS, *WRITE_TOOLS}
        assert all(item["input_schema"] and item["output_schema"]
                   for item in discovered["tools"])
        prefix = "/api/v1/incidents"

        def tool_events(incident_id):
            response = client.get("/api/v1/tools/history", params={"incident_id": incident_id})
            response.raise_for_status()
            events = response.json()["events"]
            assert all(row["incident_id"] == incident_id and row["transport"] == "stdio"
                       and row["duration_ms"] >= 0 for row in events)
            return events

        def post(path, body=None):
            response = client.post(path, json=body) if body is not None else client.post(path)
            response.raise_for_status()
            return response.json()["incident"]

        cases = [
            ("high_cpu", 0, True, "resolved"),
            ("memory_exhaustion", 0, True, "resolved"),
            ("service_downtime", 0, True, "resolved"),
            ("disk_exhaustion", 0, True, "resolved"),
            ("database_connections", 0, True, "resolved"),
            ("high_cpu", 1, True, "resolved"),
            ("disk_exhaustion", 3, True, "exhausted"),
            ("service_downtime", 0, False, "rejected"),
        ]
        for scenario, failures, approved, expected in cases:
            state = post(prefix, {"title": f"HTTP smoke: {scenario}", "scenario": scenario,
                                  "simulated_failures": failures})
            path = f"{prefix}/{state['id']}"
            assert client.post(f"{path}/approval", json={
                "approved": True, "plan_version": 1,
            }).status_code == 409
            state = post(f"{path}/start")
            assert state["status"] == "awaiting_approval" and state["attempts"] == 0
            assert not any(row["tool"] in WRITE_TOOLS for row in tool_events(state["id"]))
            for _ in range(3):
                prior_version = state["plan_version"]
                prior_action = state["plan"][-1]["action"]
                state = post(f"{path}/approval", {"approved": approved,
                                                 "plan_version": state["plan_version"]})
                if state["status"] != "awaiting_approval":
                    break
                assert state["plan_version"] == prior_version + 1
                assert state["approved_version"] is None and not state["verification_passed"]
                if state["attempts"] == 1:
                    assert state["plan"][-1]["action"] != prior_action
                before = len(tool_events(state["id"]))
                assert client.post(f"{path}/approval", json={
                    "approved": True, "plan_version": prior_version,
                }).status_code == 409
                assert len(tool_events(state["id"])) == before
            assert state["status"] == expected, state
            history = client.get(f"{path}/history")
            history.raise_for_status()
            assert history.json()[-1]["agent"] == "reporting"
            assert client.get(path).json()["incident"]["status"] == expected
            events = tool_events(state["id"])
            assert all(row["status"] == "ok" for row in events)
            writes = [row for row in events if row["tool"] in WRITE_TOOLS]
            assert len(writes) == state["attempts"]
            assert [row["approved_version"] for row in writes] == list(
                range(1, state["attempts"] + 1)
            )
            assert client.post(f"{path}/approval", json={
                "approved": True, "plan_version": state["plan_version"],
            }).status_code == 409
            assert len(tool_events(state["id"])) == len(events)
            print(f"PASS {scenario}: failures={failures}, outcome={expected}")
        print("PASS direct health, proxied health, frontend HTTP, and 8 proxied workflow cases")
        print("PASS 11 MCP tools, scoped history, fresh approval, rejection and duplicate prevention")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5173")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    run(args.base_url, args.api_url)
