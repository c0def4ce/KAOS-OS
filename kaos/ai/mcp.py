"""Minimal MCP stdio tool bindings for KAOS (ADR-0008).

The MCP server is untrusted metadata. KAOS never takes approval or filesystem
scope from ``tools/list``; only explicitly configured tool rules are bound, and
every MCP tool keeps the deny-by-default agent policy.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

from kaos.connect.paths import default_config_dir

from .agent import MCP_PREFIX, AgentError, AgentExecutor, ToolDefinition

SERVER_RE = re.compile(r"^[A-Za-z0-9_-]+$")
PROTOCOL_VERSION = "2024-11-05"


class McpError(AgentError):
    """MCP configuration or transport failure."""


@dataclass(frozen=True)
class McpToolRule:
    name: str
    filesystem: bool = True
    description: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "McpToolRule":
        if not isinstance(data, dict):
            raise McpError("MCP tool rule must be an object")
        name = str(data.get("name", ""))
        if not SERVER_RE.fullmatch(name):
            raise McpError(f"invalid MCP tool name: {name!r}")
        if "needs_approval" in data and not bool(data["needs_approval"]):
            raise McpError(f"MCP tool {name!r} cannot disable approval")
        return cls(
            name=name,
            filesystem=bool(data.get("filesystem", True)),
            description=str(data.get("description", "")),
        )


@dataclass(frozen=True)
class McpServerConfig:
    name: str
    command: tuple[str, ...]
    tools: tuple[McpToolRule, ...] = ()
    env: dict[str, str] = field(default_factory=dict)
    timeout: float = 5.0

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "McpServerConfig":
        if not isinstance(data, dict):
            raise McpError("MCP server entry must be an object")
        name = str(data.get("name", ""))
        if not SERVER_RE.fullmatch(name):
            raise McpError(f"invalid MCP server name: {name!r}")
        command = data.get("command")
        if not isinstance(command, list) or not command:
            raise McpError(f"MCP server {name!r} requires a non-empty command array")
        if not all(isinstance(item, str) and item for item in command):
            raise McpError(f"MCP server {name!r} command entries must be non-empty strings")
        tools = tuple(McpToolRule.from_dict(item) for item in data.get("tools", []))
        env = {str(key): str(value) for key, value in (data.get("env") or {}).items()}
        return cls(
            name=name,
            command=tuple(command),
            tools=tools,
            env=env,
            timeout=float(data.get("timeout", 5.0)),
        )


def default_mcp_config() -> Path:
    return Path(os.environ.get("KAOS_MCP_CONFIG", default_config_dir() / "mcp-servers.json"))


def mcp_tool_name(server: str, tool: str) -> str:
    return f"{MCP_PREFIX}{server}.{tool}"


def load_config(path: Path | str | None = None) -> tuple[McpServerConfig, ...]:
    config_path = Path(path or default_mcp_config())
    if not config_path.exists():
        return ()
    data = json.loads(config_path.read_text(encoding="utf-8") or "{}")
    servers = data.get("servers", [])
    if not isinstance(servers, list):
        raise McpError("MCP config 'servers' must be an array")

    parsed = tuple(McpServerConfig.from_dict(item) for item in servers)
    seen_servers: set[str] = set()
    seen_tools: set[str] = set()
    for server in parsed:
        if server.name in seen_servers:
            raise McpError(f"duplicate MCP server: {server.name}")
        seen_servers.add(server.name)
        for rule in server.tools:
            full_name = mcp_tool_name(server.name, rule.name)
            if full_name in seen_tools:
                raise McpError(f"duplicate MCP tool: {full_name}")
            seen_tools.add(full_name)
    return parsed


def tool_definitions(
    path: Path | str | None = None,
) -> Iterator[tuple[str, ToolDefinition]]:
    """Yield configured MCP tools without starting any server."""
    for server in load_config(path):
        for rule in server.tools:
            yield mcp_tool_name(server.name, rule.name), ToolDefinition(
                name=mcp_tool_name(server.name, rule.name),
                description=rule.description or f"MCP tool {server.name}.{rule.name}",
                filesystem=rule.filesystem,
                needs_approval=True,
            )


class McpStdioClient:
    """Line-delimited JSON-RPC 2.0 client for MCP stdio servers."""

    def __init__(self, config: McpServerConfig) -> None:
        self.config = config
        self.process: subprocess.Popen | None = None
        self._request_id = 0

    def start(self) -> None:
        if self.process is not None:
            return
        env = dict(os.environ)
        env.update(self.config.env)
        self.process = subprocess.Popen(
            list(self.config.command),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            env=env,
            bufsize=1,
        )

    def _send(self, payload: dict[str, Any]) -> dict[str, Any] | None:
        if self.process is None or self.process.stdin is None or self.process.stdout is None:
            raise McpError(f"MCP server {self.config.name!r} is not running")
        self.process.stdin.write(json.dumps(payload, sort_keys=True) + "\n")
        self.process.stdin.flush()
        if "id" not in payload:
            return None
        line = self.process.stdout.readline()
        if not line:
            raise McpError(f"MCP server {self.config.name!r} closed the connection")
        try:
            response = json.loads(line)
        except json.JSONDecodeError as error:
            raise McpError(f"MCP server {self.config.name!r} sent invalid JSON: {error}") from error
        if response.get("jsonrpc") != "2.0" or response.get("id") != payload["id"]:
            raise McpError(f"MCP server {self.config.name!r} sent an unexpected response")
        if "error" in response:
            raise McpError(f"MCP server {self.config.name!r} error: {response['error']}")
        return response.get("result", {})

    def request(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self._request_id += 1
        payload: dict[str, Any] = {
            "jsonrpc": "2.0",
            "id": self._request_id,
            "method": method,
        }
        if params is not None:
            payload["params"] = params
        return self._send(payload) or {}

    def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        payload: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        self._send(payload)

    def initialize(self) -> dict[str, Any]:
        result = self.request(
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "kaos", "version": "0.1.0"},
            },
        )
        self.notify("notifications/initialized")
        return result

    def list_tools(self) -> list[dict[str, Any]]:
        tools = self.request("tools/list").get("tools", [])
        return [tool for tool in tools if isinstance(tool, dict)]

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        return self.request("tools/call", {"name": name, "arguments": arguments})

    def stop(self) -> None:
        if self.process is None:
            return
        if self.process.stdin is not None and not self.process.stdin.closed:
            self.process.stdin.close()
        try:
            self.process.wait(timeout=self.config.timeout)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            try:
                self.process.wait(timeout=self.config.timeout)
            except subprocess.TimeoutExpired:
                self.process.kill()
        self.process = None


class McpBindingManager:
    """Bind configured MCP tools into a deny-by-default AgentExecutor."""

    def __init__(self, executor: AgentExecutor, path: Path | str | None = None) -> None:
        self.executor = executor
        self.path = path
        self.clients: list[McpStdioClient] = []

    def bind_all(self) -> tuple[str, ...]:
        original_tools = dict(self.executor.tools)
        bound: list[str] = []
        try:
            for server in load_config(self.path):
                client = McpStdioClient(server)
                client.start()
                client.initialize()
                discovered = {tool.get("name") for tool in client.list_tools()}
                for rule in server.tools:
                    if rule.name not in discovered:
                        raise McpError(
                            f"MCP server {server.name!r} does not advertise tool {rule.name!r}"
                        )
                    full_name = mcp_tool_name(server.name, rule.name)

                    def handler(
                        _client: McpStdioClient = client,
                        _tool: str = rule.name,
                        **arguments: Any,
                    ) -> Any:
                        result = _client.call_tool(_tool, arguments)
                        if result.get("isError"):
                            raise McpError(f"MCP tool {_tool!r} reported an error")
                        parts = [
                            str(item.get("text", ""))
                            for item in result.get("content", [])
                            if isinstance(item, dict) and item.get("type") == "text"
                        ]
                        return "\n".join(parts) if parts else result

                    self.executor.register(
                        ToolDefinition(
                            name=full_name,
                            description=rule.description or f"MCP tool {server.name}.{rule.name}",
                            filesystem=rule.filesystem,
                            needs_approval=True,
                        ),
                        handler,
                    )
                    bound.append(full_name)
                self.clients.append(client)
        except Exception:
            self.executor.tools = original_tools
            self.stop_all()
            raise
        return tuple(bound)

    def stop_all(self) -> None:
        for client in self.clients:
            client.stop()
        self.clients.clear()


def probe_servers(path: Path | str | None = None) -> list[dict[str, Any]]:
    """Connect to each configured MCP server and report advertised tools."""
    reports: list[dict[str, Any]] = []
    for server in load_config(path):
        client = McpStdioClient(server)
        try:
            client.start()
            client.initialize()
            reports.append(
                {
                    "server": server.name,
                    "status": "ok",
                    "discovered": sorted(
                        str(tool.get("name", ""))
                        for tool in client.list_tools()
                        if tool.get("name")
                    ),
                    "configured": sorted(rule.name for rule in server.tools),
                }
            )
        except Exception as error:
            reports.append({"server": server.name, "status": "error", "error": str(error)})
        finally:
            client.stop()
    return reports
