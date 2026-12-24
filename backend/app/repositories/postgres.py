from contextlib import contextmanager
from copy import deepcopy
from datetime import UTC, datetime
from threading import RLock

from sqlalchemy import create_engine, delete, select, text
from sqlalchemy.orm import sessionmaker

from app.core.database import sqlalchemy_url
from app.repositories.memory import verified_facts
from app.repositories.models import (
    AgentExecutionModel,
    ApprovalDecisionModel,
    AuditEventModel,
    IncidentModel,
    InfrastructureMetricSnapshotModel,
    ProviderTokenUsageModel,
    RemediationPlanModel,
    ToolExecutionModel,
    VerifiedEpisodeModel,
    WorkflowExecutionModel,
)
from app.schemas.incident import IncidentState


class PostgresIncidentRepository:
    """Transactional incident projection and relational execution history."""

    def __init__(self, database_url: str, pool_size: int = 5, max_overflow: int = 5,
                 metric_retention: int = 2400):
        self.engine = create_engine(sqlalchemy_url(database_url), pool_pre_ping=True,
                                    pool_size=max(2, pool_size), max_overflow=max_overflow,
                                    connect_args={"connect_timeout": 5}, hide_parameters=True)
        self.session_factory = sessionmaker(self.engine, expire_on_commit=False)
        self._local_lock = RLock()
        self.metric_retention = metric_retention

    @property
    @contextmanager
    def lock(self):
        # Database-wide, transaction-scoped lock survives neither disconnect nor crash.
        # All OpsPilot instances serialize transitions, including checkpoint reconciliation.
        with self._local_lock, self.engine.begin() as connection:
            connection.execute(text("SELECT pg_advisory_xact_lock(643206001)"))
            yield

    def reserve_tool_call(self, incident_id):
        with self.session_factory.begin() as session:
            row = session.get(WorkflowExecutionModel, incident_id, with_for_update=True)
            if row is None or row.tool_calls >= 24:
                from app.integrations.gemini import ProviderError
                raise ProviderError("mcp_tool_budget_exhausted", 429)
            row.tool_calls += 1

    def record_tool(self, record):
        with self.session_factory.begin() as session:
            session.add(ToolExecutionModel(
                incident_id=record["incident_id"], tool=record["tool"], agent=record["agent"],
                status=record["status"], plan_version=record["arguments"]["plan_version"],
                arguments_json=record["arguments"], result_json={"status": record["status"]},
                occurred_at=datetime.fromisoformat(record["timestamp"])))

    def get(self, incident_id: str) -> IncidentState:
        with self.session_factory() as session:
            row = session.get(IncidentModel, incident_id)
            if row is None:
                raise KeyError(incident_id)
            return deepcopy(row.state_json)

    def list(self) -> list[IncidentState]:
        with self.session_factory() as session:
            return [deepcopy(row.state_json) for row in session.scalars(
                select(IncidentModel).order_by(IncidentModel.created_at.desc()).limit(100)
            )]

    def full(self) -> bool:
        with self.session_factory() as session:
            return session.scalar(select(IncidentModel.id).limit(100).offset(99)) is not None

    def save(self, state: IncidentState):
        now = datetime.now(UTC)
        with self.session_factory.begin() as session:
            row = session.get(IncidentModel, state["id"])
            if row is None:
                row = IncidentModel(id=state["id"], title=state["title"],
                                    scenario=state["scenario"], created_at=now,
                                    updated_at=now, state_json=deepcopy(state),
                                    status=state["status"], provider=state["provider"],
                                    mode=state["mode"], plan_version=state["plan_version"])
                session.add(row)
            else:
                row.title = state["title"]
                row.status = state["status"]
                row.provider = state["provider"]
                row.mode = state["mode"]
                row.plan_version = state["plan_version"]
                row.updated_at = now
                row.state_json = deepcopy(state)
            session.execute(delete(AgentExecutionModel).where(AgentExecutionModel.incident_id == state["id"]))
            for item in state.get("history", []):
                session.add(AgentExecutionModel(incident_id=state["id"], sequence=item["sequence"],
                    agent=item["agent"], status=item["status"], message=item["message"],
                    attempt=item["attempt"], plan_version=item["plan_version"],
                    occurred_at=datetime.fromisoformat(item["timestamp"])))
                audit = session.scalar(select(AuditEventModel).where(
                    AuditEventModel.incident_id == state["id"],
                    AuditEventModel.event_key == f"agent:{item['sequence']}"))
                if audit is None:
                    session.add(AuditEventModel(incident_id=state["id"], event_key=f"agent:{item['sequence']}",
                        event_type="agent.execution", payload_json=item,
                        occurred_at=datetime.fromisoformat(item["timestamp"])))
            if state.get("plan"):
                plan = session.scalar(select(RemediationPlanModel).where(
                    RemediationPlanModel.incident_id == state["id"],
                    RemediationPlanModel.plan_version == state["plan_version"]))
                if plan is None:
                    session.add(RemediationPlanModel(incident_id=state["id"], plan_version=state["plan_version"],
                        plan_json=state["plan"], rationale=state.get("plan_rationale", ""), created_at=now))
                else:
                    plan.plan_json = state["plan"]
                    plan.rationale = state.get("plan_rationale", "")
            for item in state.get("history", []):
                if item["agent"] == "approval" and item["status"] in {"approved", "rejected"}:
                    approved = item["status"] == "approved"
                    existing = session.scalar(select(ApprovalDecisionModel).where(
                        ApprovalDecisionModel.incident_id == state["id"],
                        ApprovalDecisionModel.plan_version == item["plan_version"],
                        ApprovalDecisionModel.approved == approved))
                    if existing is None:
                        session.add(ApprovalDecisionModel(incident_id=state["id"],
                            plan_version=item["plan_version"], approved=approved,
                            comment=item["message"][:500], decided_at=datetime.fromisoformat(item["timestamp"])))
            if state.get("observation", {}).get("metrics"):
                session.add(InfrastructureMetricSnapshotModel(incident_id=state["id"],
                    metrics_json=state["observation"]["metrics"], simulated=True, sampled_at=now))
                session.flush()
                keep = select(InfrastructureMetricSnapshotModel.id).order_by(
                    InfrastructureMetricSnapshotModel.id.desc()).limit(self.metric_retention)
                session.execute(delete(InfrastructureMetricSnapshotModel).where(
                    InfrastructureMetricSnapshotModel.id.not_in(keep)))
            session.execute(delete(ProviderTokenUsageModel).where(
                ProviderTokenUsageModel.incident_id == state["id"]))
            session.add(ProviderTokenUsageModel(incident_id=state["id"], provider=state["provider"],
                usage_json=state.get("token_usage", {}), recorded_at=now))
            workflow = session.get(WorkflowExecutionModel, state["id"])
            if workflow is None:
                workflow = WorkflowExecutionModel(incident_id=state["id"], thread_id=state["id"],
                    checkpoint_backend="postgresql", state=state["status"], last_checkpoint_at=now,
                    interrupted=state["status"] == "awaiting_approval")
                session.add(workflow)
            else:
                workflow.state = state["status"]
                workflow.last_checkpoint_at = now
                workflow.interrupted = state["status"] == "awaiting_approval"
            facts = verified_facts(state)
            if facts is not None:
                episode = session.scalar(select(VerifiedEpisodeModel).where(
                    VerifiedEpisodeModel.incident_id == state["id"]))
                if episode is None:
                    session.add(VerifiedEpisodeModel(incident_id=state["id"], scenario=state["scenario"],
                        facts_json=facts, verified_at=now))
                else:
                    episode.facts_json = facts
                    episode.verified_at = now
