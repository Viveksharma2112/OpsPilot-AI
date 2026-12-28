from fastapi import APIRouter, Depends, Request

from app.schemas.knowledge import KnowledgeDocument, KnowledgeQuery
from app.services.incidents import WorkflowError
from app.api.auth import current_user, require_roles

router = APIRouter(tags=["knowledge and runtime"])


def knowledge_call(operation):
    try:
        return operation()
    except ValueError:
        raise WorkflowError(422, "Knowledge request rejected: credentials, capacity, or invalid data") from None
    except Exception:  # noqa: BLE001 - never expose third-party or document contents in errors
        raise WorkflowError(503, "Local knowledge store or embedding model unavailable") from None


@router.get("/runtime")
def runtime(request: Request, user=Depends(current_user)):
    settings = request.app.state.settings
    provider = request.app.state.incident_service.provider
    return {"provider": provider.name, "mode": "live_llm" if provider.name == "gemini"
            else "deterministic_mock", "model": provider.model,
            "gemini_key_configured": bool(settings.gemini_api_key),
            "embedding_model": request.app.state.knowledge.embedding.name,
            "remediation": "simulation_only", "request_budget": settings.llm_max_requests,
            "persistence_backend": settings.persistence_backend,
            "workflow_stream": "sse",
            "usage": provider.usage}


@router.get("/knowledge")
def documents(request: Request, user=Depends(current_user)):
    return knowledge_call(request.app.state.knowledge.list_documents)


@router.post("/knowledge", status_code=201)
def ingest(body: KnowledgeDocument, request: Request, user=Depends(require_roles("Admin"))):
    return knowledge_call(lambda: request.app.state.knowledge.ingest(body))


@router.post("/knowledge/seed")
def seed(request: Request, user=Depends(require_roles("Admin"))):
    return knowledge_call(request.app.state.knowledge.seed)


@router.post("/knowledge/search")
def search(body: KnowledgeQuery, request: Request, user=Depends(current_user)):
    return knowledge_call(lambda: request.app.state.knowledge.search(
        body.query, body.scenario, body.limit,
    ))


@router.delete("/knowledge/{document_id}")
def delete(document_id: str, request: Request, user=Depends(require_roles("Admin"))):
    knowledge_call(lambda: request.app.state.knowledge.delete(document_id))
    return {"deleted": document_id}
