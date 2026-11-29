"""Tests for KAOS MCP tool bindings and their agent-safety integration."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from kaos.ai.agent import (
    TRUSTED,
    UNTRUSTED,
    AgentError,
    AgentExecutor,
    AgentPolicy,
    AuditLog,
    ToolCall,
)
from kaos.ai.mcp import (
    McpBindingManager,
    McpError,
    McpStdioClient,
    load_config,
    mcp_tool_name,
    probe_servers,
    tool_definitions,
)


def config_text(tool_extra: str = "") -> str:
    tools = [
        {
            "name": "echo",
            "description": "echo text",
            "filesystem": False,
        }
    ]
    if tool_extra:
        tools.append(json.loads(tool_extra))
    return json.dumps(
        {
            "servers": [
                {
                    "name": "fake",
                    "command": ["python3", "/tmp/fake-mcp.py"],
                    "tools": tools,
                }
            ]
        }
    )


class RecordingStringIO(io.StringIO):
    def __init__(self) -> None:
        super().__init__()
        self.written: list[str] = []

    def write(self, text: str) -> int:
        self.written.append(text)
        return super().write(text)


class FakeProcess:
    def __init__(self, responses: list[dict]) -> None:
        self.stdin = RecordingStringIO()
        self.stdout = io.StringIO("".join(json.dumps(item) + "\n" for item in responses))
        self.stderr = None

    def wait(self, timeout: float | None = None) -> int:
        return 0


class TestMcpConfig(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "mcp.json"

    def test_load_and_namespace(self):
        self.path.write_text(config_text(), encoding="utf-8")
        servers = load_config(self.path)
        self.assertEqual(len(servers), 1)
        self.assertEqual(servers[0].name, "fake")
        self.assertEqual(servers[0].tools[0].name, "echo")
        self.assertEqual(mcp_tool_name("fake", "echo"), "mcp.fake.echo")
        definitions = dict(tool_definitions(self.path))
        self.assertIn("mcp.fake.echo", definitions)
        self.assertTrue(definitions["mcp.fake.echo"].needs_approval)
        self.assertFalse(definitions["mcp.fake.echo"].filesystem)

    def test_missing_config_is_empty(self):
        self.assertEqual(load_config(self.path), ())

    def test_rejects_unsafe_options(self):
        self.path.write_text(config_text('{"name": "extra", "needs_approval": false}'), encoding="utf-8")
        with self.assertRaisesRegex(McpError, "cannot disable approval"):
            load_config(self.path)

        self.path.write_text(
            json.dumps({"servers": [{"name": "bad.name", "command": ["x"]}]}),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(McpError, "invalid MCP server name"):
            load_config(self.path)

    def test_probe_reports_server_status(self):
        class ProbeClient:
            def __init__(self, config):
                self.config = config

            def start(self):
                return None

            def initialize(self):
                return {}

            def list_tools(self):
                return [{"name": "echo"}]

            def stop(self):
                return None

        self.path.write_text(config_text(), encoding="utf-8")
        with patch("kaos.ai.mcp.McpStdioClient", ProbeClient):
            reports = probe_servers(self.path)
        self.assertEqual(reports[0]["status"], "ok")
        self.assertEqual(reports[0]["discovered"], ["echo"])
        self.assertEqual(reports[0]["configured"], ["echo"])


class TestMcpStdioClient(unittest.TestCase):
    def test_json_rpc_roundtrip(self):
        responses = [
            {
                "jsonrpc": "2.0",
                "id": 1,
                "result": {"protocolVersion": "2024-11-05"},
            },
            {"jsonrpc": "2.0", "id": 2, "result": {"tools": [{"name": "echo"}]}},
            {
                "jsonrpc": "2.0",
                "id": 3,
                "result": {"content": [{"type": "text", "text": "echo:hi"}]},
            },
        ]
        process = FakeProcess(responses)
        from kaos.ai.mcp import McpServerConfig

        client = McpStdioClient(
            McpServerConfig(name="fake", command=["python3", "/tmp/fake-mcp.py"])
        )
        with patch("subprocess.Popen", return_value=process):
            client.start()
            self.assertEqual(client.initialize()["protocolVersion"], "2024-11-05")
            self.assertEqual(client.list_tools()[0]["name"], "echo")
            result = client.call_tool("echo", {"text": "hi"})
            client.stop()

        self.assertEqual(result["content"][0]["text"], "echo:hi")
        sent = [json.loads(chunk) for chunk in process.stdin.written]
        self.assertEqual(sent[0]["method"], "initialize")
        self.assertEqual(sent[1]["method"], "notifications/initialized")
        self.assertNotIn("id", sent[1])
        self.assertEqual(sent[2]["method"], "tools/list")
        self.assertEqual(sent[3]["method"], "tools/call")
        self.assertEqual(sent[3]["params"]["arguments"], {"text": "hi"})


class TestMcpBindingManager(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "mcp.json"
        self.path.write_text(config_text(), encoding="utf-8")
        self.audit_path = Path(self.temp.name) / "audit.jsonl"

    def _manager(self, approved: tuple[str, ...], allow_untrusted: bool = False):
        policy = AgentPolicy(
            approved_tools=approved,
            allowed_directories=(self.temp.name,),
            allow_untrusted_tools=allow_untrusted,
        )
        executor = AgentExecutor(policy, AuditLog(self.audit_path))
        return executor, McpBindingManager(executor, self.path)

    def test_binding_requires_approval_and_is_audited(self):
        class FakeClient:
            def __init__(self, config):
                self.config = config

            def start(self):
                return None

            def initialize(self):
                return {}

            def list_tools(self):
                return [{"name": "echo"}, {"name": "unconfigured"}]

            def call_tool(self, name, arguments):
                return {"content": [{"type": "text", "text": "echo:" + arguments.get("text", "")}]}

            def stop(self):
                return None

        executor, manager = self._manager(("mcp.fake.echo",))
        with patch("kaos.ai.mcp.McpStdioClient", FakeClient):
            self.assertEqual(manager.bind_all(), ("mcp.fake.echo",))
            result = executor.execute(ToolCall("mcp.fake.echo", {"text": "hi"}, TRUSTED))
            manager.stop_all()

        self.assertEqual(result, "echo:hi")
        events = AuditLog(self.audit_path).read()
        self.assertEqual([event.tool for event in events], ["mcp.fake.echo"])
        self.assertEqual(events[0].decision, "allow")

    def test_unconfigured_tool_is_not_registered(self):
        class FakeClient:
            def __init__(self, config):
                self.config = config

            def start(self):
                return None

            def initialize(self):
                return {}

            def list_tools(self):
                return [{"name": "unconfigured"}]

            def call_tool(self, name, arguments):
                return {"content": []}

            def stop(self):
                return None

        executor, manager = self._manager(("mcp.fake.echo",))
        with patch("kaos.ai.mcp.McpStdioClient", FakeClient):
            with self.assertRaisesRegex(McpError, "does not advertise tool"):
                manager.bind_all()
        self.assertEqual(executor.tools, {})

    def test_unapproved_and_untrusted_calls_are_denied(self):
        class FakeClient:
            def __init__(self, config):
                self.config = config

            def start(self):
                return None

            def initialize(self):
                return {}

            def list_tools(self):
                return [{"name": "echo"}]

            def call_tool(self, name, arguments):
                return {"content": [{"type": "text", "text": "ok"}]}

            def stop(self):
                return None

        with patch("kaos.ai.mcp.McpStdioClient", FakeClient):
            unapproved, unapproved_manager = self._manager(())
            unapproved_manager.bind_all()
            with self.assertRaisesRegex(AgentError, "not approved"):
                unapproved.execute(ToolCall("mcp.fake.echo", {"text": "hi"}, TRUSTED))
            unapproved_manager.stop_all()

            untrusted, untrusted_manager = self._manager(
                ("mcp.fake.echo",), allow_untrusted=True
            )
            untrusted_manager.bind_all()
            with self.assertRaisesRegex(AgentError, "MCP tools may not"):
                untrusted.execute(ToolCall("mcp.fake.echo", {"text": "hi"}, UNTRUSTED))
            untrusted_manager.stop_all()

        decisions = [event.decision for event in AuditLog(self.audit_path).read()]
        self.assertEqual(decisions, ["deny", "deny"])


if __name__ == "__main__":
    unittest.main()
