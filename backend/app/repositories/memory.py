"""Only verified simulator facts are durable; never persist free-form LLM/user text."""
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from app.integrations.simulator import healthy, validate_plan


def verified_facts(state: dict) -> dict | None:
    if state["status"] != "resolved" or not state["verification_passed"]:
        return None
    if not healthy(state["scenario"], state["observation"]):
        return None
    validate_plan(state["scenario"], state["plan"])
    if not any(item["agent"] == "approval" and item["status"] == "approved"
               and item["plan_version"] == state["plan_version"] for item in state["history"]):
        return None
    return {"actions": [task["action"] for task in state["plan"]],
            "attempts": int(state["attempts"]), "outcome": "verified_simulated_resolution",
            "reasoning_mode": "live_llm" if state["mode"] == "live_llm" else "deterministic_mock"}


class EpisodeMemory:
    def __init__(self, path: Path):
        self.path = path

    def connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=10)
        connection.execute("""CREATE TABLE IF NOT EXISTS episodes (
            id TEXT PRIMARY KEY, scenario TEXT NOT NULL, facts TEXT NOT NULL, created_at TEXT NOT NULL
        )""")
        return connection

    def remember(self, state: dict) -> bool:
        facts = verified_facts(state)
        if facts is None:
            return False
        incident_id = str(UUID(state["id"]))
        # Allowlisted enums/numbers only: no title, logs, prompts, diagnosis, report, or comments.
        connection = self.connect()
        try:
            with connection:
                connection.execute("INSERT OR IGNORE INTO episodes VALUES (?, ?, ?, ?)",
                                   (incident_id, state["scenario"], json.dumps(facts),
                                    datetime.now(UTC).isoformat()))
        finally:
            connection.close()
        return True

    def relevant(self, scenario: str, limit: int = 3) -> list[dict]:
        connection = self.connect()
        try:
            rows = connection.execute(
                "SELECT id, scenario, facts, created_at FROM episodes WHERE scenario = ? "
                "ORDER BY created_at DESC LIMIT ?", (scenario, limit),
            ).fetchall()
            return [{"id": f"episode:{row[0]}", "scenario": row[1], **json.loads(row[2]),
                     "created_at": row[3]} for row in rows]
        finally:
            connection.close()
