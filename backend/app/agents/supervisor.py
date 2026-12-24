from app.agents.common import event
from app.schemas.incident import IncidentState


def supervisor(state: IncidentState) -> dict:
    if state["attempts"] == 0:
        return {"status": "running", "next_agent": "monitoring",
                "tasks": ["Collect evidence", "Diagnose", "Plan", "Request approval",
                          "Simulate remediation", "Verify and reflect", "Report"],
                **event(state, "supervisor", "Decomposed incident into seven bounded tasks")}
    if state["verification_passed"]:
        status, route = "resolved", "reporting"
    elif state["attempts"] >= state["max_attempts"]:
        status, route = "exhausted", "reporting"
    else:
        status, route = "running", "planning"
    return {"status": status, "next_agent": route,
            **event(state, "supervisor", f"Route to {route}; attempts={state['attempts']}")}
