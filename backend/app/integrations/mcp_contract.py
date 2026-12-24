"""Closed contracts shared by the actual stdio client and server."""
import hashlib
import hmac
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.incident import Scenario

READ_TOOLS = (
    "get_server_metrics", "get_server_logs", "check_service_health", "check_disk_usage",
    "check_database_connections", "search_runbooks", "retrieve_incident_memory", "verify_recovery",
)
WRITE_TOOLS = ("restart_simulated_service", "clear_simulated_cache", "scale_simulated_resources")
ACTION_TOOL = {
    "restart_service": WRITE_TOOLS[0], "restore_service_snapshot": WRITE_TOOLS[0],
    "recycle_worker": WRITE_TOOLS[0], "reset_pool": WRITE_TOOLS[0],
    "release_cache": WRITE_TOOLS[1], "rotate_logs": WRITE_TOOLS[1],
    "throttle_worker": WRITE_TOOLS[2], "rebalance_workers": WRITE_TOOLS[2],
    "expand_simulated_volume": WRITE_TOOLS[2], "resize_simulated_pool": WRITE_TOOLS[2],
}


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    metrics: dict[str, float] = Field(max_length=10)
    logs: list[str] = Field(max_length=20)


class ToolContext(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    incident_id: str = Field(pattern=r"^[a-f0-9-]{36}$")
    scenario: Scenario
    observation: Observation
    plan: list[dict[str, str]] = Field(max_length=2)
    plan_version: int = Field(ge=0)
    approved_version: int | None
    attempts: int = Field(ge=0, le=3)
    max_attempts: int = Field(ge=1, le=3)
    simulated_failures: int = Field(ge=0, le=3)
    authorized_tool: str
    expires: float


class ToolRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    context: ToolContext
    signature: str = Field(pattern=r"^[a-f0-9]{64}$")


class ToolResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    status: Literal["ok"] = "ok"
    infrastructure: Literal["simulated"] = "simulated"
    observation: Observation | None = None
    items: list[dict] = Field(default_factory=list, max_length=5)
    healthy: bool | None = None


class SourceResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    id: str = Field(max_length=150)
    text: str = Field(max_length=1000)
    distance: float
    document_id: str = Field(max_length=60)
    title: str = Field(max_length=120)
    scenario: Scenario
    chunk: int = Field(ge=0)
    trust: Literal["untrusted_reference"]


class MemoryResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(pattern=r"^episode:[a-f0-9-]{36}$")
    scenario: Scenario
    actions: list[str] = Field(min_length=2, max_length=2)
    attempts: int = Field(ge=1, le=3)
    outcome: Literal["verified_simulated_resolution"]
    reasoning_mode: Literal["live_llm", "deterministic_mock"]
    created_at: str = Field(max_length=50)


def signature(context: ToolContext, key: str) -> str:
    payload = json.dumps(context.model_dump(), sort_keys=True, separators=(",", ":"))
    return hmac.new(key.encode(), payload.encode(), hashlib.sha256).hexdigest()
