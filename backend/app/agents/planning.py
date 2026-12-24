from app.agents.common import event
from app.integrations.gemini import ProviderError
from app.integrations.providers import ReasoningProvider
from app.integrations.simulator import validate_plan
from app.schemas.incident import IncidentState


def build_planning(provider: ReasoningProvider):
    def planning(state: IncidentState) -> dict:
        result = provider.reason("planning", state)
        plan = result["steps"]
        try:
            validate_plan(state["scenario"], plan)
            if (provider.name == "gemini" and state["attempts"] > 0 and state["plan"]
                    and plan[1]["action"] == state["plan"][1]["action"]):
                raise ValueError("Repeated ineffective action")
        except (ValueError, KeyError, TypeError):
            raise ProviderError("unsafe_or_ineffective_plan_rejected") from None
        version = state["plan_version"] + 1
        updated = {**state, "plan_version": version}
        return {"plan": plan, "plan_sources": result["source_ids"],
                "plan_rationale": result["summary"], "plan_version": version, "approved_version": None,
                "status": "awaiting_approval",
                **event(updated, "planning", f"Plan {version} requires fresh human approval")}
    return planning
