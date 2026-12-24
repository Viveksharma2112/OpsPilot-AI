import logging
from contextlib import nullcontext
from datetime import UTC, datetime
from uuid import uuid4

from langgraph.types import Command
from langsmith import tracing_context

from app.agents.common import event
from app.integrations.gemini import ProviderError
from app.integrations.providers import ReasoningProvider, create_provider
from app.repositories.incidents import InMemoryIncidentRepository
from app.schemas.incident import ApprovalDecision, CreateIncident, IncidentResponse, IncidentState
from app.workflows.incident import build_graph

logger = logging.getLogger("opspilot")


class WorkflowError(Exception):
    def __init__(self, code: int, message: str):
        self.code = code
        self.message = message


class IncidentService:
    def __init__(self, provider: ReasoningProvider | None = None, knowledge=None, memory=None,
                 tools=None, repository=None, checkpointer=None, event_hub=None):
        self.repository = repository or InMemoryIncidentRepository()
        self.provider = provider or create_provider()
        self.memory = memory
        self.tools = tools
        if tools is not None and hasattr(self.repository, "reserve_tool_call"):
            tools.persistence = self.repository
        self.event_hub = event_hub
        self.graph = build_graph(self.provider, knowledge, memory, tools, checkpointer)

    def _publish(self, state: IncidentState, event_type: str = "incident.updated"):
        if self.event_hub:
            self.event_hub.publish(state["id"], event_type, {"incident": state})

    def create(self, request: CreateIncident) -> IncidentState:
        with self.repository.lock:
            if self.repository.full():
                raise WorkflowError(503, "Local incident capacity reached (100)")
            state: IncidentState = {
                "id": str(uuid4()), "title": request.title, "scenario": request.scenario,
                "status": "created", "mode": "live_llm" if self.provider.name == "gemini"
                else "deterministic_mock", "provider": self.provider.name,
                "model": self.provider.model, "token_usage": dict.fromkeys(self.provider.usage, 0),
                "sources": [], "memories": [], "diagnosis_evidence": [], "diagnosis_sources": [],
                "plan_sources": [], "plan_rationale": "", "report_sources": [],
                "memory_saved": False, "memory_warning": None,
                "created_at": datetime.now(UTC).isoformat(),
                "observation": {"metrics": {}, "logs": []}, "diagnosis": "", "tasks": [],
                "plan": [], "plan_version": 0, "approved_version": None, "attempts": 0,
                "max_attempts": request.max_attempts,
                "simulated_failures": request.simulated_failures,
                "verification_passed": False, "reflection": "", "report": "", "error": None,
                "next_agent": "supervisor", "history": [],
            }
            self.repository.save(state)
            self._publish(state, "incident.created")
            logger.info("incident_created", extra={"incident_id": state["id"], "agent": "system"})
            return state

    def _get(self, incident_id: str) -> IncidentState:
        try:
            state = self.repository.get(incident_id)
        except KeyError:
            raise WorkflowError(404, "Incident not found") from None
        if not hasattr(self.repository, "engine") or state["status"] in {
            "resolved", "rejected", "exhausted", "failed"
        }:
            return state
        snapshot = self.graph.get_state({"configurable": {"thread_id": incident_id}})
        if not snapshot.values:
            return state
        recovered = IncidentResponse(incident=snapshot.values).incident
        if recovered["history"] == state["history"] and state["status"] != "running":
            return state
        interrupted = any(task.interrupts for task in snapshot.tasks)
        if not ((interrupted and recovered["status"] == "awaiting_approval") or
                (not snapshot.next and recovered["status"] in {
                    "resolved", "rejected", "exhausted"})):
            # A crash between steps/effects is uncertain. Never automatically replay remediation.
            recovered["status"] = "failed"
            recovered["approved_version"] = None
            recovered["error"] = "Interrupted transition requires review; automatic replay disabled"
            recovered["history"] += event(recovered, "system", recovered["error"], "failed")["history"]
        recovered["token_usage"] = state["token_usage"]
        if self.memory and recovered["status"] == "resolved":
            recovered["memory_saved"] = self.memory.remember(recovered)
        self.repository.save(recovered)
        self._publish(recovered, "recovery.snapshot")
        return recovered

    def get(self, incident_id: str) -> IncidentState:
        with self.repository.lock:
            return self._get(incident_id)

    def list(self) -> list[IncidentState]:
        with self.repository.lock:
            return [self._get(state["id"]) for state in self.repository.list()]

    def start(self, incident_id: str) -> IncidentState:
        with self.repository.lock:
            state = self._get(incident_id)
            if state["status"] != "created":
                raise WorkflowError(409, "Workflow already started; retrieve its current state")
            return self._run(state, state)

    def decide(self, incident_id: str, decision: ApprovalDecision) -> IncidentState:
        with self.repository.lock:
            state = self._get(incident_id)
            if state["status"] != "awaiting_approval":
                raise WorkflowError(409, "Workflow is not awaiting approval")
            if decision.plan_version != state["plan_version"]:
                raise WorkflowError(409, "Stale plan version; retrieve and review the current plan")
            return self._run(state, Command(resume=decision.model_dump()))

    def _run(self, state: IncidentState, graph_input) -> IncidentState:
        config = {"configurable": {"thread_id": state["id"]}, "recursion_limit": 40}
        before = dict(self.provider.usage)
        prior_usage = dict(state["token_usage"])

        def usage():
            return {key: prior_usage[key] + self.provider.usage[key] - before[key] for key in before}
        try:
            # Never export mock incident data via environment-enabled LangSmith tracing.
            with tracing_context(enabled=False), self.tools.session() if self.tools else nullcontext():
                for values in self.graph.stream(graph_input, config=config, stream_mode="values",
                                                durability="sync"):
                    progress = IncidentResponse(incident=values).incident
                    progress["token_usage"] = usage()
                    self.repository.save(progress)
                    self._publish(progress, "workflow.updated")
                snapshot = self.graph.get_state(config)
            result = IncidentResponse(incident=snapshot.values).incident
        except Exception as exc:  # noqa: BLE001 - fail closed at the workflow boundary
            logger.error("workflow_exception:%s", type(exc).__name__,
                         extra={"incident_id": state["id"], "agent": "system"})
            # Preserve completed checkpoint history while failing closed to further mutations.
            try:
                values = self.graph.get_state(config).values
                if values:
                    state = IncidentResponse(incident=values).incident
            except Exception as snapshot_error:  # noqa: BLE001 - fallback to last valid state
                logger.warning("checkpoint_unavailable:%s", type(snapshot_error).__name__,
                               extra={"incident_id": state["id"], "agent": "system"})
            state["status"] = "failed"
            state["approved_version"] = None
            state["token_usage"] = usage()
            state["error"] = (exc.code if isinstance(exc, ProviderError) else
                              "Workflow failed safely; no real infrastructure was modified")
            state["history"] += event(state, "system", state["error"], "failed")["history"]
            self.repository.save(state)
            self._publish(state, "workflow.completed")
            logger.error("workflow_failed", extra={"incident_id": state["id"], "agent": "system"})
            raise WorkflowError(exc.status if isinstance(exc, ProviderError) else 500,
                                state["error"]) from None
        result["token_usage"] = usage()
        if self.memory and result["status"] == "resolved":
            try:
                result["memory_saved"] = self.memory.remember(result)
            except Exception:  # noqa: BLE001 - memory failure must not fabricate a saved resolution
                result["memory_warning"] = "Verified resolution was not saved to durable memory"
        self.repository.save(result)
        self._publish(result, "workflow.completed" if result["status"] in {"resolved", "rejected", "exhausted", "failed"}
                      else "workflow.updated")
        return result
