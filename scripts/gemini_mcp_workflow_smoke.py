"""Explicit one-incident live smoke; five requests maximum, no retries or billing changes."""
import json
import logging

from app.core.config import get_settings
from app.integrations.gemini import GeminiProvider
from app.integrations.mcp_client import MCPClient
from app.integrations.simulator import validate_plan
from app.repositories.memory import EpisodeMemory
from app.schemas.incident import ApprovalDecision, CreateIncident
from app.services.incidents import IncidentService, WorkflowError


def main():
    logging.disable(logging.CRITICAL)
    settings = get_settings().model_copy(update={"llm_retries": 0, "llm_max_requests": 5})
    provider = GeminiProvider(settings)
    tools = MCPClient(settings.data_dir)
    service = IncidentService(provider, memory=EpisodeMemory(settings.data_dir / "episodes.sqlite3"),
                              tools=tools)
    try:
        state = service.create(CreateIncident(title="Explicit Gemini MCP smoke simulation",
                                             scenario="service_downtime", max_attempts=1))
        state = service.start(state["id"])
        assert state["status"] == "awaiting_approval" and state["attempts"] == 0
        validate_plan(state["scenario"], state["plan"])
        # User-authorized smoke fixture submits a version-bound decision through normal service.
        state = service.decide(state["id"], ApprovalDecision(approved=True,
                                                             plan_version=state["plan_version"]))
        assert state["status"] == "resolved" and state["verification_passed"]
        assert state["attempts"] == 1 and state["memory_saved"]
        assert 0 < provider.usage["requests"] <= 5
        assert all(row["status"] == "ok" for row in tools.history)
        assert any(row["agent"] == "diagnosis" for row in tools.history)
        assert sum(row["agent"] == "execution" for row in tools.history) == 1
        result = {"status": state["status"], "model": provider.model, "usage": provider.usage,
                  "mcp_calls": len(tools.history), "memory_saved": state["memory_saved"],
                  "simulation_only": True}
        print(json.dumps(result))
        return 0 if state["status"] == "resolved" else 1
    except WorkflowError as exc:
        print(json.dumps({"status": "failed", "code": exc.message, "http_status": exc.code,
                          "usage": provider.usage,
                          "mcp_calls": len(tools.history)}))
        return 1
    except Exception:  # noqa: BLE001 - never print raw provider data or exceptions
        print(json.dumps({"status": "failed", "code": "live_mcp_smoke_failed",
                          "usage": provider.usage}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
