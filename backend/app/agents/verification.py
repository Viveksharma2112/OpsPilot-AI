from app.agents.common import event
from app.integrations.simulator import healthy
from app.schemas.incident import IncidentState


def build_verification(provider, tools=None):
    def verification(state: IncidentState) -> dict:
        # The LLM explains the outcome but cannot declare an unhealthy simulation recovered.
        passed = (tools.call("verify_recovery", state, "verification")["healthy"] if tools
                  else healthy(state["scenario"], state["observation"]))
        result = provider.reason("reflection", {**state, "verification_passed": passed})
        return {"verification_passed": passed, "reflection": result["summary"],
                **event(state, "verification", result["summary"], "passed" if passed else "failed")}
    return verification
