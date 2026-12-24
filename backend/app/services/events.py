import asyncio
import time
from collections import defaultdict, deque
from copy import deepcopy
from datetime import UTC, datetime
from threading import RLock


class EventHub:
    """Thread-safe bounded replay. Recovery snapshots cover gaps and process restarts."""

    def __init__(self, limit: int = 2400, heartbeat_seconds: int = 15):
        self.limit = limit
        self.heartbeat_seconds = heartbeat_seconds
        self._events = defaultdict(lambda: deque(maxlen=limit))
        self._sequence = time.time_ns()
        self._lock = RLock()

    def publish(self, incident_id: str, event_type: str, payload: dict) -> dict:
        with self._lock:
            self._sequence += 1
            event = {"id": str(self._sequence), "type": event_type,
                     "incident_id": incident_id, "timestamp": datetime.now(UTC).isoformat(),
                     "payload": deepcopy(payload)}
            self._events[incident_id].append(event)
            return deepcopy(event)

    def replay(self, incident_id: str, after: int = 0) -> list[dict]:
        with self._lock:
            return deepcopy([event for event in self._events[incident_id]
                             if int(event["id"]) > after])

    def cursor(self) -> int:
        with self._lock:
            return self._sequence

    def retained(self, incident_id: str, cursor: int) -> bool:
        with self._lock:
            return any(int(event["id"]) == cursor for event in self._events[incident_id])

    async def subscribe(self, incident_id: str, after: int = 0):
        # Polling avoids accessing asyncio queues from synchronous FastAPI worker threads.
        while True:
            for event in self.replay(incident_id, after):
                after = int(event["id"])
                yield event
            await asyncio.sleep(0.05)
