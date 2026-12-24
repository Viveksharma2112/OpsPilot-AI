from app.agents.common import event
from app.integrations.simulator import observe
from app.schemas.incident import IncidentState


def monitoring(state: IncidentState) -> dict:
    return {"observation": observe(state["scenario"]),
            **event(state, "monitoring", "Collected simulated metrics and logs")}


def build_monitoring(tools=None):
    if tools is None:
        return monitoring

    def node(state):
        metrics = tools.call("get_server_metrics", state, "monitoring")["observation"]["metrics"]
        logs = tools.call("get_server_logs", state, "monitoring")["observation"]["logs"]
        return {"observation": {"metrics": metrics, "logs": logs},
                **event(state, "monitoring", "Collected simulated evidence via actual MCP stdio")}
    return node
