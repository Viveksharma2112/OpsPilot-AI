from app.agents.common import event
from app.integrations.providers import ReasoningProvider
from app.schemas.incident import IncidentState


def build_diagnosis(provider: ReasoningProvider, tools=None):
    def diagnosis(state: IncidentState) -> dict:
        if tools:
            names = (provider.select_diagnostic_tools(state) if provider.name == "gemini" else
                     [{"service_downtime": "check_service_health",
                       "disk_exhaustion": "check_disk_usage",
                       "database_connections": "check_database_connections"}.get(
                           state["scenario"], "get_server_metrics")])
            metrics = dict(state["observation"]["metrics"])
            for name in names:
                metrics.update(tools.call(name, state, "diagnosis")["observation"]["metrics"])
            state = {**state, "observation": {**state["observation"], "metrics": metrics}}
        result = provider.reason("diagnosis", state)
        return {"observation": state["observation"],
                "diagnosis": result["summary"], "diagnosis_evidence": result["evidence"],
                "diagnosis_sources": result["source_ids"],
                **event(state, "diagnosis", result["summary"])}
    return diagnosis
