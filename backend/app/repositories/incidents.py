from copy import deepcopy
from threading import RLock

from app.schemas.incident import IncidentState


class InMemoryIncidentRepository:
    """Single-process bounded storage. The lock also serializes checkpoint transitions."""

    def __init__(self, capacity: int = 100):
        self.capacity = capacity
        self.lock = RLock()
        self._incidents: dict[str, IncidentState] = {}

    def get(self, incident_id: str) -> IncidentState:
        return deepcopy(self._incidents[incident_id])

    def save(self, state: IncidentState):
        self._incidents[state["id"]] = deepcopy(state)

    def list(self) -> list[IncidentState]:
        return deepcopy(list(self._incidents.values()))

    def full(self) -> bool:
        return len(self._incidents) >= self.capacity
