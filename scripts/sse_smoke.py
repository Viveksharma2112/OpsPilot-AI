"""Actual HTTP SSE framing, idle heartbeat, replay and snapshot recovery in mock mode."""
import json
from concurrent.futures import ThreadPoolExecutor

import httpx


def events(response):
    item = {}
    for line in response.iter_lines():
        if line.startswith(":"):
            yield {"heartbeat": True}
        elif line.startswith("id: "):
            item["id"] = line[4:]
        elif line.startswith("data: "):
            item["data"] = json.loads(line[6:])
        elif not line and "data" in item:
            yield item
            item = {}


def main():
    with httpx.Client(base_url="http://127.0.0.1:5173/api/v1", timeout=60) as client:
        runtime = client.get("/runtime")
        runtime.raise_for_status()
        if runtime.json()["mode"] != "deterministic_mock":
            raise RuntimeError("SSE smoke requires mock mode")
        response = client.post("/incidents", json={"title": "SSE acceptance",
                                                  "scenario": "service_downtime"})
        response.raise_for_status()
        key = response.json()["incident"]["id"]
        path = f"/incidents/{key}"
        with client.stream("GET", path + "/events") as stream:
            stream.raise_for_status()
            assert stream.headers["content-type"].startswith("text/event-stream")
            iterator = events(stream)
            assert next(iterator)["data"]["type"] == "recovery.snapshot"
            assert next(iterator)["heartbeat"]
            assert next(iterator)["heartbeat"]
            with ThreadPoolExecutor(max_workers=1) as pool:
                started = pool.submit(client.post, path + "/start")
                updates = []
                for item in iterator:
                    if "data" in item:
                        updates.append(item)
                        if item["data"]["payload"]["incident"]["status"] == "awaiting_approval":
                            break
                started.result().raise_for_status()
                assert len(updates) >= 2, "Expected per-node workflow events"
        cursor = updates[-1]["id"]
        rejected = client.post(path + "/approval", json={"approved": False, "plan_version": 1})
        rejected.raise_for_status()
        with client.stream("GET", path + "/events", headers={"Last-Event-ID": cursor}) as stream:
            for item in events(stream):
                if "data" in item and item["data"]["type"] == "workflow.completed":
                    assert item["data"]["payload"]["incident"]["status"] == "rejected"
                    break
        with client.stream("GET", path + "/events", headers={"Last-Event-ID": "1"}) as stream:
            item = next(events(stream))
            assert item["data"]["type"] == "recovery.snapshot"
            assert item["data"]["payload"]["incident"]["status"] == "rejected"
    print("PASS proxied SSE framing, two idle heartbeats, per-node events, reconnect replay, gap snapshot")


if __name__ == "__main__":
    main()
