import asyncio
import json
import time
from types import SimpleNamespace

import pytest
from app.integrations.gemini import ProviderError
from app.integrations.mcp_client import MCPClient
from app.integrations.mcp_contract import ToolResult, signature
from app.schemas.incident import ApprovalDecision, CreateIncident
from app.services.incidents import IncidentService


def incident():
    return IncidentService().create(CreateIncident(title="MCP simulation", scenario="high_cpu"))


def test_real_discovery_read_and_malformed(tmp_path):
    tools = MCPClient(tmp_path)
    with tools.session():
        assert len(tools.registry) == 11
        assert all(row["input_schema"] and row["output_schema"] for row in tools.registry)
        state = incident()
        result = tools.call("get_server_metrics", state, "monitoring")
        assert result["observation"]["metrics"]["cpu_percent"] == 98
        with pytest.raises(ProviderError, match="rejected"):
            tools.portal.call(tools.invoke, "get_server_metrics", {"request": {"command": "bad"}})
        request = tools.request("get_server_metrics", state).model_dump()
        request["context"]["scenario"] = "disk_exhaustion"
        with pytest.raises(ProviderError, match="rejected"):
            tools.portal.call(tools.invoke, "get_server_metrics", {"request": request})
    assert tools.remote is None and tools.status == "disconnected_after_session"


def test_real_workflow_replanning_and_duplicate(tmp_path):
    tools = MCPClient(tmp_path)
    service = IncidentService(tools=tools)
    state = service.create(CreateIncident(title="MCP full workflow", scenario="high_cpu",
                                         simulated_failures=1))
    state = service.start(state["id"])
    assert state["status"] == "awaiting_approval"
    assert not any(row["agent"] == "execution" for row in tools.history)
    with pytest.raises(ProviderError, match="approval"):
        tools.call("scale_simulated_resources", state, "execution")
    approved = {**state, "status": "running", "approved_version": 1}
    state = service.decide(state["id"], ApprovalDecision(approved=True, plan_version=1))
    assert state["status"] == "awaiting_approval" and state["plan_version"] == 2
    with pytest.raises(ProviderError, match="rejected"):
        tools.call("scale_simulated_resources", approved, "execution")
    state = service.decide(state["id"], ApprovalDecision(approved=True, plan_version=2))
    assert state["status"] == "resolved" and state["attempts"] == 2
    assert all(row["transport"] == "stdio" and row["duration_ms"] >= 0 for row in tools.history)
    assert "signature" not in str(tools.history)


def test_server_boundary_requires_approval_expiry_and_allowlist(tmp_path):
    tools = MCPClient(tmp_path)
    state = incident()
    with tools.session():
        request = tools.request("get_server_metrics", state)
        request.context.authorized_tool = "scale_simulated_resources"
        request.signature = signature(request.context, tools.key)
        with pytest.raises(ProviderError, match="rejected"):
            tools.portal.call(tools.invoke, "scale_simulated_resources",
                              {"request": request.model_dump()})
        request.context.authorized_tool = "get_server_metrics"
        request.context.expires = time.time() - 10
        request.signature = signature(request.context, tools.key)
        with pytest.raises(ProviderError, match="rejected"):
            tools.portal.call(tools.invoke, "get_server_metrics", {"request": request.model_dump()})
        with pytest.raises(ProviderError, match="unknown"):
            tools.call("arbitrary_shell", state, "diagnosis")


def test_unavailable_server(tmp_path, monkeypatch):
    tools = MCPClient(tmp_path, timeout=1)
    params = tools.parameters()
    params.command = str(tmp_path / "missing.exe")
    monkeypatch.setattr(tools, "parameters", lambda: params)
    with pytest.raises(ProviderError, match="connection_or_timeout"):
        tools.discover()
    assert tools.remote is None


def test_timeout_and_output_validation(tmp_path):
    tools = MCPClient(tmp_path, timeout=0.01)
    class Slow:
        async def call_tool(self, *args):
            await asyncio.sleep(1)
    tools.remote = Slow()
    with pytest.raises(TimeoutError):
        asyncio.run(tools.invoke("get_server_metrics", {}))
    with pytest.raises(ValueError):
        ToolResult.model_validate({"infrastructure": "real"})


def test_real_stdio_timeout_cleanup(tmp_path, monkeypatch):
    script = tmp_path / "slow_server.py"
    script.write_text("import time\nfrom app.integrations import mcp_server\n"
                      "def slow(*args):\n    time.sleep(5)\n"
                      "mcp_server.execute = slow\n"
                      "mcp_server.server.run(transport='stdio')\n")
    tools = MCPClient(tmp_path)
    params = tools.parameters()
    params.args = [str(script)]
    monkeypatch.setattr(tools, "parameters", lambda: params)
    with pytest.raises(ProviderError), tools.session():
        tools.timeout = 0.05
        tools.call("get_server_metrics", incident(), "monitoring")
    assert tools.remote is None
    assert tools.history[-1]["status"] == "failed"


@pytest.mark.parametrize("calls", [[], [{"name": "restart_simulated_service", "args": {}}],
                                  [{"name": "get_server_metrics", "args": {"command": "bad"}}]])
def test_gemini_rejects_unsafe_tool_calls(calls):
    from types import SimpleNamespace

    from app.core.config import Settings
    from app.integrations.gemini import GeminiProvider

    class Client:
        def bind_tools(self, schemas, **kwargs):
            assert len(schemas) == 5 and kwargs["tool_choice"] == "any"
            return self

        def invoke(self, messages):
            return SimpleNamespace(tool_calls=calls, usage_metadata={"total_tokens": 3})

    provider = GeminiProvider(Settings(_env_file=None, GEMINI_API_KEY="unit-test"), client=Client())
    with pytest.raises(ProviderError, match="unsafe_tool_selection"):
        provider.select_diagnostic_tools(incident())
    assert provider.usage["requests"] == 1


def test_gemini_mock_transport_with_real_mcp_replans_and_saves_memory(tmp_path):
    from app.core.config import Settings
    from app.integrations.gemini import GeminiProvider
    from app.repositories.memory import EpisodeMemory
    from app.schemas.reasoning import StructuredPlan

    class Client:
        schema = None

        def bind_tools(self, schemas, **kwargs):
            self.schema = None
            return self

        def with_structured_output(self, schema, **kwargs):
            self.schema = schema
            return self

        def invoke(self, messages):
            usage = {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15}
            if self.schema is None:
                return SimpleNamespace(tool_calls=[{"name": "get_server_metrics", "args": {}}],
                                       usage_metadata=usage)
            state = json.loads(messages[1][1])
            result = {"summary": "Simulated evidence evaluated", "evidence": ["CPU metrics"],
                      "source_ids": []}
            if self.schema is StructuredPlan:
                result["steps"] = [
                    {"action": "capture_snapshot", "description": "Capture simulated metrics"},
                    {"action": "rebalance_workers" if state["attempts"] else "throttle_worker",
                     "description": "Apply allowed simulation"},
                ]
            return {"parsed": self.schema.model_validate(result), "parsing_error": None,
                    "raw": SimpleNamespace(usage_metadata=usage)}

    provider = GeminiProvider(Settings(_env_file=None, GEMINI_API_KEY="unit-test"), client=Client())
    tools = MCPClient(tmp_path)
    memory = EpisodeMemory(tmp_path / "episodes.sqlite3")
    service = IncidentService(provider, memory=memory, tools=tools)
    state = service.create(CreateIncident(title="Mock Gemini with real MCP", scenario="high_cpu",
                                         simulated_failures=1))
    state = service.start(state["id"])
    assert state["status"] == "awaiting_approval" and state["token_usage"]["requests"] == 3
    assert not any(row["agent"] == "execution" for row in tools.history)
    state = service.decide(state["id"], ApprovalDecision(approved=True, plan_version=1))
    assert state["status"] == "awaiting_approval" and state["plan_version"] == 2
    assert state["approved_version"] is None and state["plan"][-1]["action"] == "rebalance_workers"
    state = service.decide(state["id"], ApprovalDecision(approved=True, plan_version=2))
    assert state["status"] == "resolved" and state["memory_saved"]
    assert state["token_usage"]["requests"] == 7
    assert state["token_usage"]["total_tokens"] == 105
    assert len(memory.relevant("high_cpu")) == 1
    assert all(row["status"] == "ok" for row in tools.history)
    assert sum(row["agent"] == "execution" for row in tools.history) == 2


def test_mcp_child_does_not_inherit_provider_credentials(tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-secret-not-for-child")
    monkeypatch.setenv("GOOGLE_API_KEY", "another-test-secret")
    monkeypatch.setenv("LANGSMITH_API_KEY", "test-tracing-secret")
    params = MCPClient(tmp_path).parameters()
    assert not {"GEMINI_API_KEY", "GOOGLE_API_KEY", "LANGSMITH_API_KEY"} & params.env.keys()
    assert "test-secret" not in json.dumps(params.model_dump())


def test_mcp_request_budget_rejects_before_transport_and_records_failure(tmp_path):
    tools = MCPClient(tmp_path)
    state = incident()
    tools.counts[state["id"]] = 24
    with pytest.raises(ProviderError, match="budget_exhausted"):
        tools.call("get_server_metrics", state, "monitoring")
    assert tools.remote is None and tools.status == "not_connected"
    assert tools.history[-1]["error"] == "mcp_tool_budget_exhausted"
