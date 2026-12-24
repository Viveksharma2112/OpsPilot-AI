import logging
from datetime import UTC, datetime

from app.schemas.incident import Agent, IncidentState

logger = logging.getLogger("opspilot")


def event(state: IncidentState, agent: Agent, message: str, status: str = "completed") -> dict:
    logger.info("agent_event", extra={"incident_id": state["id"], "agent": agent,
                                     "agent_status": status, "attempt": state["attempts"],
                                     "plan_version": state["plan_version"]})
    return {"history": [{
        "sequence": len(state["history"]) + 1,
        "agent": agent, "status": status, "message": message,
        "timestamp": datetime.now(UTC).isoformat(),
        "attempt": state["attempts"], "plan_version": state["plan_version"],
    }]}
