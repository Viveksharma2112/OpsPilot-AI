"""Official MCP client: bounded stdio subprocess sessions, no shell invocation."""
import asyncio
import os
import secrets
import sys
import time
from contextlib import asynccontextmanager, contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import RLock

from anyio.from_thread import start_blocking_portal
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.integrations.gemini import ProviderError
from app.integrations.mcp_contract import (
    ACTION_TOOL,
    READ_TOOLS,
    WRITE_TOOLS,
    MemoryResult,
    SourceResult,
    ToolContext,
    ToolRequest,
    ToolResult,
    signature,
)
from app.integrations.simulator import validate_plan


class MCPClient:
    def __init__(self, data_dir: Path, timeout: float = 30):
        self.data_dir, self.timeout = data_dir, timeout
        self.key = secrets.token_hex(32)
        self.lock = RLock()
        self.portal = self.remote = None
        self.registry = []
        self.history = []
        self.counts = {}
        self.status = "not_connected"
        self.persistence = None

    def parameters(self):
        root = Path(__file__).resolve().parents[3]
        # Explicit child environment; GEMINI_API_KEY and root .env are never forwarded/read.
        env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR", "PATH") if key in os.environ}
        temp = root / ".data" / "mcp-temp"
        temp.mkdir(parents=True, exist_ok=True)
        env.update({"PYTHONPATH": str(root / "backend"), "PYTHONUTF8": "1",
                    "TEMP": str(temp), "TMP": str(temp), "HOME": str(temp),
                    "USERPROFILE": str(temp), "LOCALAPPDATA": str(temp), "APPDATA": str(temp),
                    "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1",
                    "OPSPILOT_MCP_SECRET": self.key, "OPSPILOT_MCP_DATA": str(self.data_dir)})
        return StdioServerParameters(command=sys.executable,
                                     args=["-m", "app.integrations.mcp_server"],
                                     env=env, cwd=str(root))

    @asynccontextmanager
    async def connection(self):
        with open(os.devnull, "w") as errors:  # noqa: ASYNC230 - OS null device only
            async with stdio_client(self.parameters(), errlog=errors) as (reader, writer):  # noqa: SIM117
                async with ClientSession(reader, writer,
                                         read_timeout_seconds=timedelta(seconds=self.timeout)) as client:
                    await asyncio.wait_for(client.initialize(), self.timeout)
                    listed = await asyncio.wait_for(client.list_tools(), self.timeout)
                    if {tool.name for tool in listed.tools} != {*READ_TOOLS, *WRITE_TOOLS}:
                        raise ValueError("Unexpected tool registry")
                    self.registry = [{"name": tool.name, "input_schema": tool.inputSchema,
                                      "output_schema": tool.outputSchema,
                                      "category": "read_only" if tool.name in READ_TOOLS
                                      else "simulated_remediation"} for tool in listed.tools]
                    self.status = "connected"
                    yield client

    @contextmanager
    def session(self):
        with self.lock:
            if self.remote is not None:
                yield
                return
            try:
                failure = None
                with start_blocking_portal() as portal:  # noqa: SIM117 - portal owns async context
                    with portal.wrap_async_context_manager(self.connection()) as client:
                        self.portal, self.remote = portal, client
                        try:
                            yield
                        except Exception as exc:  # noqa: BLE001 - preserve safe error after cleanup
                            failure = exc
                self.status = "disconnected_after_session"
                if failure is not None:
                    raise failure
            except ProviderError:
                raise
            except Exception:  # noqa: BLE001 - redact transport exceptions at boundary
                self.status = "unavailable"
                raise ProviderError("mcp_connection_or_timeout_failure", 503) from None
            finally:
                self.portal = self.remote = None

    def discover(self):
        with self.session():
            return {"status": self.status, "transport": "stdio", "infrastructure": "simulated",
                    "lifecycle": "Session closes after each workflow invocation or discovery",
                    "tools": self.registry}

    def request(self, name, state):
        if name not in (*READ_TOOLS, *WRITE_TOOLS):
            raise ProviderError("mcp_unknown_tool", 422)
        if name in WRITE_TOOLS:
            validate_plan(state["scenario"], state["plan"])
            if (state["status"] != "running" or state["approved_version"] != state["plan_version"]
                    or state["plan_version"] < 1 or state["attempts"] >= state["max_attempts"]
                    or ACTION_TOOL.get(state["plan"][-1]["action"]) != name):
                raise ProviderError("mcp_approval_required", 403)
        context = ToolContext(
            incident_id=state["id"], scenario=state["scenario"], observation=state["observation"],
            plan=state["plan"], plan_version=state["plan_version"],
            approved_version=state["approved_version"] if name in WRITE_TOOLS else None,
            attempts=state["attempts"], max_attempts=state["max_attempts"],
            simulated_failures=state["simulated_failures"], authorized_tool=name,
            expires=time.time() + self.timeout + 10,
        )
        return ToolRequest(context=context, signature=signature(context, self.key))

    async def invoke(self, name, arguments):
        result = await asyncio.wait_for(self.remote.call_tool(name, arguments), self.timeout)
        if result.isError or result.structuredContent is None:
            raise ProviderError("mcp_tool_rejected", 422)
        parsed = ToolResult.model_validate(result.structuredContent)
        if name in ("search_runbooks", "retrieve_incident_memory"):
            schema = SourceResult if name == "search_runbooks" else MemoryResult
            for item in parsed.items:
                schema.model_validate(item)
                if name == "retrieve_incident_memory":
                    validate_plan(item["scenario"], [{"action": action, "description": "fact"}
                                                    for action in item["actions"]])
        elif parsed.observation is None:
            raise ProviderError("mcp_invalid_result")
        if name == "verify_recovery" and parsed.healthy is None:
            raise ProviderError("mcp_invalid_result")
        return parsed.model_dump()

    def call(self, name, state, agent):
        started = time.monotonic()
        record = {"incident_id": state["id"], "tool": name if name in (*READ_TOOLS, *WRITE_TOOLS)
                  else "unknown", "agent": agent, "arguments": {"scenario": state["scenario"],
                  "plan_version": state["plan_version"]}, "status": "failed",
                  "approved_version": state["approved_version"] if name in WRITE_TOOLS else None,
                  "timestamp": datetime.now(UTC).isoformat(), "transport": "stdio"}
        try:
            if self.persistence is not None:
                self.persistence.reserve_tool_call(state["id"])
            count = self.counts.get(state["id"], 0)
            if count >= 24:
                raise ProviderError("mcp_tool_budget_exhausted", 429)
            self.counts[state["id"]] = count + 1
            request = self.request(name, state)
            with self.session():
                result = self.portal.call(self.invoke, name, {"request": request.model_dump()})
            record["status"] = "ok"
            return result
        except ProviderError as exc:
            record["error"] = exc.code
            raise
        except Exception:  # noqa: BLE001 - no untrusted payload in errors
            record["error"] = "mcp_invalid_request_or_result"
            raise ProviderError("mcp_invalid_request_or_result", 422) from None
        finally:
            record["duration_ms"] = round((time.monotonic() - started) * 1000, 2)
            self.history.append(record)
            self.history = self.history[-2400:]
            if self.persistence is not None:
                self.persistence.record_tool(record)
