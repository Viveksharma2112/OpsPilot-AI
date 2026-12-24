from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.agents.common import event
from app.agents.diagnosis import build_diagnosis
from app.agents.execution import execution
from app.agents.monitoring import build_monitoring
from app.agents.planning import build_planning
from app.agents.reporting import build_reporting
from app.agents.retrieval import build_retrieval
from app.agents.supervisor import supervisor
from app.agents.verification import build_verification
from app.integrations.providers import ReasoningProvider
from app.schemas.incident import ApprovalDecision, IncidentState


def approval(state: IncidentState) -> dict:
    # No side effects before interrupt: LangGraph replays this node when resuming.
    decision = ApprovalDecision.model_validate(interrupt({
        "incident_id": state["id"], "plan_version": state["plan_version"],
        "plan": state["plan"], "mode": "simulated", "message": "Approve this plan?",
    }))
    if decision.plan_version != state["plan_version"]:
        raise ValueError("Approval refers to a stale plan")
    return {"approved_version": state["plan_version"] if decision.approved else None,
            "status": "running" if decision.approved else "rejected",
            **event(state, "approval",
                    f"Human {'approved' if decision.approved else 'rejected'} plan "
                    f"{state['plan_version']}. {decision.comment}",
                    "approved" if decision.approved else "rejected")}


def build_graph(provider: ReasoningProvider, knowledge=None, memory=None, tools=None, checkpointer=None):
    graph = StateGraph(IncidentState)
    nodes = {"supervisor": supervisor, "monitoring": build_monitoring(tools),
             "diagnosis": build_diagnosis(provider, tools), "planning": build_planning(provider),
             "approval": approval, "execution": lambda state: execution(state, tools),
             "verification": build_verification(provider, tools),
             "reporting": build_reporting(provider),
             "knowledge_retrieval": build_retrieval(knowledge, memory, tools)}
    for name, node in nodes.items():
        graph.add_node(name, node)
    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges("supervisor", lambda state: state["next_agent"],
                                {name: name for name in ["monitoring", "planning", "reporting"]})
    graph.add_edge("monitoring", "knowledge_retrieval")
    graph.add_edge("knowledge_retrieval", "diagnosis")
    graph.add_edge("diagnosis", "planning")
    graph.add_edge("planning", "approval")
    graph.add_conditional_edges("approval",
                                lambda state: "reporting" if state["status"] == "rejected"
                                else "execution")
    graph.add_edge("execution", "verification")
    graph.add_edge("verification", "supervisor")
    graph.add_edge("reporting", END)
    return graph.compile(checkpointer=checkpointer or InMemorySaver())
