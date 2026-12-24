from app.agents.common import event
from app.schemas.incident import IncidentState


def build_retrieval(knowledge=None, memory=None, tools=None):
    def retrieval(state: IncidentState) -> dict:
        query = state["scenario"].replace("_", " ") + " " + " ".join(state["observation"]["logs"])
        if tools:
            sources = tools.call("search_runbooks", state, "knowledge_retrieval")["items"]
            memories = tools.call("retrieve_incident_memory", state, "knowledge_retrieval")["items"]
        else:
            sources = knowledge.search(query, state["scenario"]) if knowledge else []
            memories = memory.relevant(state["scenario"]) if memory else []
        return {"sources": sources, "memories": memories,
                **event(state, "knowledge_retrieval",
                        f"Retrieved {len(sources)} untrusted source chunks and "
                        f"{len(memories)} verified simulation memories")}
    return retrieval
