import asyncio
import json
from threading import RLock
from types import SimpleNamespace
from uuid import uuid4

import pytest
from app.api.incidents import stream_events
from app.services.events import EventHub
from app.services.incidents import WorkflowError


def request_for(hub, incident_id, headers=None):
    class Request:
        app = SimpleNamespace(state=SimpleNamespace(event_hub=hub,
            incident_service=SimpleNamespace(get=lambda key: {"id": key, "status": "current"},
                _get=lambda key: {"id": key, "status": "current"},
                repository=SimpleNamespace(lock=RLock()))))

        async def is_disconnected(self):
            return False

    request = Request()
    request.headers = headers or {}
    return request


def test_sse_framing_heartbeats_threaded_events_and_reconnect():
    async def run():
        hub = EventHub(heartbeat_seconds=0.01)
        key = uuid4()
        response = await stream_events(key, request_for(hub, key))
        stream = response.body_iterator
        snapshot = await anext(stream)
        assert "\nevent: recovery.snapshot\ndata: " in snapshot and snapshot.endswith("\n\n")
        assert "\\n" not in snapshot
        assert await anext(stream) == ": heartbeat\n\n"
        assert await anext(stream) == ": heartbeat\n\n"
        first = await asyncio.to_thread(hub.publish, str(key), "workflow.updated", {"value": 1})
        while True:
            frame = await asyncio.wait_for(anext(stream), 1)
            if "event:" in frame:
                break
        assert json.loads(frame.split("data: ")[1])["id"] == first["id"]
        await stream.aclose()
        second = hub.publish(str(key), "workflow.completed", {"value": 2})
        response = await stream_events(key, request_for(hub, key, {"Last-Event-ID": first["id"]}))
        frame = await asyncio.wait_for(anext(response.body_iterator), 1)
        assert second["id"] in frame and "workflow.completed" in frame
        await response.body_iterator.aclose()
        restarted = EventHub()
        response = await stream_events(key, request_for(restarted, key,
                                                        {"Last-Event-ID": second["id"]}))
        assert "recovery.snapshot" in await anext(response.body_iterator)
        await response.body_iterator.aclose()
    asyncio.run(run())


def test_missing_sse_incident_fails_before_response_headers():
    async def run():
        request = request_for(EventHub(), uuid4())

        def missing(key):
            raise WorkflowError(404, "Incident not found")

        request.app.state.incident_service.get = missing
        with pytest.raises(WorkflowError) as error:
            await stream_events(uuid4(), request)
        assert error.value.code == 404
    asyncio.run(run())
