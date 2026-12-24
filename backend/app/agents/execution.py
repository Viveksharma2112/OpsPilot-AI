from app.agents.common import event
from app.integrations.mcp_contract import ACTION_TOOL
from app.integrations.simulator import remediate
from app.schemas.incident import IncidentState


def execution(state: IncidentState, tools=None) -> dict:
    if state["approved_version"] != state["plan_version"] or state["status"] != "running":
        raise ValueError("Current plan has not been approved")
    if state["attempts"] >= state["max_attempts"]:
        raise ValueError("Attempt budget exhausted")
    attempt = state["attempts"] + 1
    if tools:
        observation = tools.call(ACTION_TOOL[state["plan"][-1]["action"]], state,
                                 "execution")["observation"]
    else:
        observation = remediate(state["scenario"], state["observation"], state["plan"],
                                succeeds=attempt > state["simulated_failures"])
    return {"attempts": attempt, "observation": observation, "approved_version": None,
            **event({**state, "attempts": attempt}, "execution",
                    "Allowlisted simulation applied to in-memory metrics only")}
