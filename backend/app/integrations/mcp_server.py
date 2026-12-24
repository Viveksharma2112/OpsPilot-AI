"""Local MCP stdio server. No shell, network infrastructure, or credential loading."""
import hmac
import logging
import os
import sqlite3
import time
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from app.integrations.mcp_contract import (
    ACTION_TOOL,
    READ_TOOLS,
    WRITE_TOOLS,
    ToolRequest,
    ToolResult,
    signature,
)
from app.integrations.simulator import healthy, observe, remediate, validate_plan

server = FastMCP("OpsPilot simulated infrastructure")


def execute(name: str, request: ToolRequest) -> ToolResult:
    ctx = request.context
    key = os.environ["OPSPILOT_MCP_SECRET"]
    if (not hmac.compare_digest(signature(ctx, key), request.signature)
            or ctx.expires < time.time() or ctx.authorized_tool != name):
        raise ValueError("Unauthorized tool request")
    root = Path(__file__).resolve().parents[3] / ".data"
    data_dir = Path(os.environ["OPSPILOT_MCP_DATA"]).resolve()
    if not data_dir.is_relative_to(root.resolve()):
        raise ValueError("Storage outside workspace rejected")
    observation = ctx.observation.model_dump()
    if not observation["metrics"]:
        observation = observe(ctx.scenario)
    if name in WRITE_TOOLS:
        validate_plan(ctx.scenario, ctx.plan)
        if (ctx.approved_version != ctx.plan_version or ctx.plan_version < 1
                or ctx.attempts >= ctx.max_attempts
                or ACTION_TOOL.get(ctx.plan[-1]["action"]) != name):
            raise ValueError("Current approved plan required")
        data_dir.mkdir(parents=True, exist_ok=True)
        # Reserve before effects. A timeout is not permission to replay an uncertain mutation.
        with sqlite3.connect(data_dir / "mcp_executions.sqlite3") as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS executions "
                         "(incident TEXT, version INTEGER, PRIMARY KEY (incident, version))")
            try:
                conn.execute("INSERT INTO executions VALUES (?, ?)",
                             (ctx.incident_id, ctx.plan_version))
            except sqlite3.IntegrityError:
                raise ValueError("Duplicate remediation rejected") from None
        return ToolResult(observation=remediate(
            ctx.scenario, observation, ctx.plan,
            succeeds=ctx.attempts + 1 > ctx.simulated_failures,
        ))
    if name == "search_runbooks":
        from app.services.knowledge import KnowledgeService
        items = KnowledgeService(data_dir).search(ctx.scenario.replace("_", " "), ctx.scenario)
        return ToolResult(items=items)
    if name == "retrieve_incident_memory":
        from app.repositories.memory import EpisodeMemory
        return ToolResult(items=EpisodeMemory(data_dir / "episodes.sqlite3").relevant(ctx.scenario))
    if name == "verify_recovery":
        return ToolResult(healthy=healthy(ctx.scenario, observation), observation=observation)
    if name == "get_server_logs":
        return ToolResult(observation={"metrics": {}, "logs": observation["logs"]})
    if name == "get_server_metrics":
        return ToolResult(observation={"metrics": observation["metrics"], "logs": []})
    defaults = {"check_service_health": ("service_available", 1.0),
                "check_disk_usage": ("disk_percent", 50.0),
                "check_database_connections": ("connection_utilization", 30.0)}
    metric, default = defaults[name]
    return ToolResult(observation={"metrics": {metric: observation["metrics"].get(metric, default)},
                                   "logs": []})


def register(name: str):
    def tool(request: ToolRequest) -> ToolResult:
        try:
            return execute(name, request)
        except Exception:  # noqa: BLE001 - sanitize third-party and validation errors
            # MCP error text never includes submitted arguments, documents, or secrets.
            raise ValueError("Tool request rejected or unavailable") from None
    server.tool(name=name, description=f"{name}: simulated resources only; signed context required.",
                annotations=ToolAnnotations(readOnlyHint=name in READ_TOOLS,
                                            destructiveHint=False,
                                            openWorldHint=False))(tool)


for tool_name in (*READ_TOOLS, *WRITE_TOOLS):
    register(tool_name)

if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    # Load native numerical libraries before starting stdio worker threads on Windows.
    import chromadb  # noqa: F401
    server.run(transport="stdio")
