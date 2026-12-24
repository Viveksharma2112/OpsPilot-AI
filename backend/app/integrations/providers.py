"""Explicit mock/live provider boundary. No silent fallback."""
from typing import Protocol

from langchain_core.runnables import RunnableLambda
from langsmith import tracing_context

from app.integrations.simulator import SCENARIOS
from app.schemas.incident import Observation, Scenario, Task


class ReasoningProvider(Protocol):
    name: str
    def reason(self, operation: str, state: dict) -> dict: ...

    def diagnose(self, scenario: Scenario, observation: Observation) -> str: ...

    def plan(self, scenario: Scenario, attempts: int, reflection: str) -> list[Task]: ...


class DeterministicMockProvider:
    name = "deterministic_mock"

    def __init__(self):
        self.chain = RunnableLambda(self._respond)
        self.model = "deterministic-rules-v1"
        self.usage = {"requests": 0, "input_tokens": 0, "output_tokens": 0,
                      "total_tokens": 0, "unknown_usage_requests": 0}

    def reason(self, operation: str, state: dict) -> dict:
        sources = [item["id"] for item in state.get("sources", [])][:2]
        sources += [item["id"] for item in state.get("memories", [])][:1]
        result = {"summary": "", "evidence": [str(state["observation"]["metrics"])],
                  "source_ids": sources}
        if operation == "diagnosis":
            result["summary"] = self.diagnose(state["scenario"], state["observation"])
        elif operation == "planning":
            result["summary"] = "Deterministic plan based on metrics and previous verification"
            result["steps"] = self.plan(state["scenario"], state["attempts"], state["reflection"])
        elif operation == "reflection":
            result["summary"] = ("Simulated metrics meet the recovery threshold."
                                 if state["verification_passed"] else
                                 "Metrics remain unhealthy; prior action was ineffective. "
                                 "Use the fallback and request fresh approval if budget permits.")
        else:
            result["summary"] = (
                f"Deterministic mock report: {state['scenario']} ended as {state['status']} "
                f"after {state['attempts']} simulated attempt(s). No real host was modified."
            )
        return result

    @staticmethod
    def _respond(request: dict):
        metric, _, _, explanation, primary, fallback = SCENARIOS[request["scenario"]]
        if request["operation"] == "diagnose":
            value = request["observation"]["metrics"][metric]
            return f"Deterministic rule: {explanation}; observed {metric}={value}."
        action = fallback if request["attempts"] > 0 and request["reflection"] else primary
        return [
            {"action": "capture_snapshot", "description": "Capture an in-memory simulation snapshot"},
            {"action": action, "description": f"Simulate {action.replace('_', ' ')}"},
        ]

    def diagnose(self, scenario: Scenario, observation: Observation) -> str:
        with tracing_context(enabled=False):
            return self.chain.invoke({"operation": "diagnose", "scenario": scenario,
                                      "observation": observation})

    def plan(self, scenario: Scenario, attempts: int, reflection: str) -> list[Task]:
        with tracing_context(enabled=False):
            return self.chain.invoke({"operation": "plan", "scenario": scenario,
                                      "attempts": attempts, "reflection": reflection})


def create_provider(name: str = "deterministic_mock", settings=None) -> ReasoningProvider:
    if name == "gemini" and settings is not None:
        from app.integrations.gemini import GeminiProvider
        return GeminiProvider(settings)
    if name != "deterministic_mock":
        raise ValueError("Only deterministic_mock is implemented; remote providers are disabled")
    return DeterministicMockProvider()
