from uuid import UUID

from fastapi import APIRouter, Depends, Request

from app.integrations.gemini import ProviderError
from app.services.incidents import WorkflowError
from app.api.auth import current_user

router = APIRouter(tags=["MCP tools"])


@router.get("/tools")
def registry(request: Request, user=Depends(current_user)):
    try:
        return request.app.state.incident_service.tools.discover()
    except ProviderError as exc:
        raise WorkflowError(exc.status, exc.code) from None


@router.get("/tools/history")
def history(request: Request, incident_id: UUID | None = None, user=Depends(current_user)):
    tools = request.app.state.incident_service.tools
    with tools.lock:
        return {"status": tools.status, "transport": "stdio", "infrastructure": "simulated",
                "events": [row for row in tools.history
                           if incident_id is None or row["incident_id"] == str(incident_id)]}
