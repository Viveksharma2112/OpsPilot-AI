import operator
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from typing_extensions import TypedDict

Scenario = Literal["high_cpu", "memory_exhaustion", "service_downtime", "disk_exhaustion",
                   "database_connections"]
Status = Literal["created", "running", "awaiting_approval", "resolved", "rejected",
                 "exhausted", "failed"]
Agent = Literal["supervisor", "monitoring", "diagnosis", "planning", "execution",
                "verification", "reporting", "approval", "system", "knowledge_retrieval"]


class Observation(TypedDict):
    metrics: dict[str, float]
    logs: list[str]


class Task(TypedDict):
    action: str
    description: str


class HistoryEvent(TypedDict):
    sequence: int
    agent: Agent
    status: str
    message: str
    timestamp: str
    attempt: int
    plan_version: int


class IncidentState(TypedDict):
    id: str
    title: str
    scenario: Scenario
    status: Status
    mode: Literal["deterministic_mock", "live_llm"]
    provider: str
    model: str
    token_usage: dict[str, int]
    sources: list[dict]
    memories: list[dict]
    diagnosis_evidence: list[str]
    diagnosis_sources: list[str]
    plan_sources: list[str]
    plan_rationale: str
    report_sources: list[str]
    memory_saved: bool
    memory_warning: str | None
    created_at: str
    observation: Observation
    diagnosis: str
    tasks: list[str]
    plan: list[Task]
    plan_version: int
    approved_version: int | None
    attempts: int
    max_attempts: int
    simulated_failures: int
    verification_passed: bool
    reflection: str
    report: str
    error: str | None
    next_agent: str
    history: Annotated[list[HistoryEvent], operator.add]


class CreateIncident(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=3, max_length=120)
    scenario: Scenario
    max_attempts: int = Field(default=3, ge=1, le=3, strict=True)
    simulated_failures: int = Field(default=0, ge=0, le=3, strict=True)


class ApprovalDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    approved: bool = Field(strict=True)
    plan_version: int = Field(ge=1, strict=True)
    comment: str = Field(default="", max_length=500)


class IncidentResponse(BaseModel):
    incident: IncidentState
