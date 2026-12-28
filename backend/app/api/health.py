from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "OpsPilot AI API"
    version: str = "0.6.0"
    mode: Literal["simulated"] = "simulated"
    timestamp: datetime


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Process liveness only; no workflow, database, or external-service checks."""
    return HealthResponse(timestamp=datetime.now(UTC))


@router.get("/ready")
def ready() -> dict:
    """Readiness contract remains local and deterministic; startup validates configured persistence."""
    return {"status": "ready", "service": "OpsPilot AI API", "version": "0.6.0"}
