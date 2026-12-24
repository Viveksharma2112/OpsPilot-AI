from app.agents.common import event
from app.schemas.incident import IncidentState


def build_reporting(provider):
    def reporting(state: IncidentState) -> dict:
        result = provider.reason("reporting", state)
        return {"report": result["summary"], "report_sources": result["source_ids"],
                **event(state, "reporting", result["summary"])}
    return reporting
