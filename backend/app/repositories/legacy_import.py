"""Atomic, idempotent import of allowlisted legacy facts; sources are read-only."""
import json
import sqlite3
from datetime import datetime
from uuid import UUID

from sqlalchemy.dialects.postgresql import insert

from app.integrations.mcp_contract import MemoryResult
from app.integrations.simulator import validate_plan
from app.repositories.models import LegacyExecutionReservationModel, VerifiedEpisodeModel


def read_rows(path, query):
    if not path.exists():
        return []
    connection = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        return connection.execute(query).fetchall()
    finally:
        connection.close()


def import_legacy(repository, data_dir, apply=False):
    episodes = []
    for key, scenario, raw, created_at in read_rows(data_dir / "episodes.sqlite3",
            "SELECT id, scenario, facts, created_at FROM episodes"):
        key = str(UUID(key))
        value = MemoryResult.model_validate({"id": f"episode:{key}", "scenario": scenario,
                                            "created_at": created_at, **json.loads(raw)})
        validate_plan(scenario, [{"action": action, "description": "fact"}
                                 for action in value.actions])
        timestamp = datetime.fromisoformat(created_at)
        if timestamp.tzinfo is None:
            raise ValueError("Legacy timestamps must have time zones")
        episodes.append({"incident_id": key, "scenario": scenario, "verified_at": timestamp,
                         "facts_json": value.model_dump(exclude={"id", "scenario", "created_at"})})
    reservations = []
    for key, version in read_rows(data_dir / "mcp_executions.sqlite3",
                                 "SELECT incident, version FROM executions"):
        if type(version) is not int or not 1 <= version <= 3:
            raise ValueError("Invalid legacy reservation version")
        reservations.append({"incident_id": str(UUID(key)), "plan_version": version})
    if apply:
        with repository.lock, repository.session_factory.begin() as session:
            for model, rows in ((VerifiedEpisodeModel, episodes),
                                (LegacyExecutionReservationModel, reservations)):
                for row in rows:
                    session.execute(insert(model).values(**row).on_conflict_do_nothing())
    return {"verified_episodes": len(episodes), "execution_reservations": len(reservations),
            "applied": apply, "sources_unchanged": True}
