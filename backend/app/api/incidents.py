import asyncio
import json
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from app.schemas.incident import ApprovalDecision, CreateIncident, HistoryEvent, IncidentResponse
from app.services.incidents import IncidentService
from app.api.auth import current_user, require_roles

router = APIRouter(prefix="/incidents", tags=["simulated incidents"])


def service(request: Request) -> IncidentService:
    return request.app.state.incident_service


@router.post("", response_model=IncidentResponse, status_code=201)
def create_incident(body: CreateIncident, request: Request, user=Depends(require_roles("Admin", "Operator"))):
    return {"incident": service(request).create(body)}


@router.get("", response_model=list[IncidentResponse])
def list_incidents(request: Request, user=Depends(current_user)):
    return [{"incident": state} for state in service(request).list()]


@router.get("/{incident_id}", response_model=IncidentResponse)
def get_incident(incident_id: UUID, request: Request, user=Depends(current_user)):
    return {"incident": service(request).get(str(incident_id))}


@router.post("/{incident_id}/start", response_model=IncidentResponse)
def start_workflow(incident_id: UUID, request: Request, user=Depends(require_roles("Admin", "Operator"))):
    return {"incident": service(request).start(str(incident_id))}


@router.post("/{incident_id}/approval", response_model=IncidentResponse)
def decide_remediation(incident_id: UUID, body: ApprovalDecision, request: Request,
                      user=Depends(require_roles("Admin", "Operator"))):
    result = service(request).decide(str(incident_id), body)
    request.app.state.auth._audit(user["id"], "approval_decision", str(incident_id),
                                  {"approved": body.approved, "plan_version": body.plan_version})
    return {"incident": result}


@router.get("/{incident_id}/history", response_model=list[HistoryEvent])
def get_history(incident_id: UUID, request: Request, user=Depends(current_user)):
    return service(request).get(str(incident_id))["history"]


@router.get("/{incident_id}/events")
async def stream_events(incident_id: UUID, request: Request):
    from starlette.concurrency import run_in_threadpool

    current_user(request)
    hub = request.app.state.event_hub
    incident_id = str(incident_id)
    await run_in_threadpool(service(request).get, incident_id)
    try:
        after = max(0, int(request.headers.get("Last-Event-ID", "0")))
    except ValueError:
        after = 0

    def frame(item):
        return (f"id: {item['id']}\nevent: {item['type']}\n"
                f"data: {json.dumps(item, separators=(',', ':'))}\n\n")

    async def body():
        cursor = after
        if not hub.retained(incident_id, after):
            def recovery():
                active = service(request)
                # Snapshot and watermark share the transition lock: no regression or missed update.
                with active.repository.lock:
                    return active._get(incident_id), hub.cursor()

            current, cursor = await run_in_threadpool(recovery)
            yield frame({"id": str(cursor), "type": "recovery.snapshot",
                         "incident_id": incident_id, "payload": {"incident": current}})
        iterator = hub.subscribe(incident_id, cursor)
        pending = asyncio.create_task(iterator.__anext__())
        try:
            while not await request.is_disconnected():
                done, _ = await asyncio.wait({pending}, timeout=hub.heartbeat_seconds)
                if not done:
                    yield ": heartbeat\n\n"
                    continue
                yield frame(pending.result())
                pending = asyncio.create_task(iterator.__anext__())
        finally:
            pending.cancel()
            await asyncio.gather(pending, return_exceptions=True)
            await iterator.aclose()

    return StreamingResponse(body(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "Connection": "keep-alive",
                                      "X-Accel-Buffering": "no"})
