"""HTTP server for the OpenAI-compatible KAOS AI endpoint."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from .api import OpenAICompatibleAPI
from .models import ModelRegistry
from .runtime import LlamaCppRuntime


class Handler(BaseHTTPRequestHandler):
    api: OpenAICompatibleAPI

    def _body(self) -> Any:
        length = int(self.headers.get("Content-Length", "0") or "0")
        return json.loads(self.rfile.read(length).decode("utf-8")) if length else None

    def _dispatch(self, method: str) -> None:
        try:
            status, payload = self.api.handle(method, self.path, self._body())
        except json.JSONDecodeError:
            status, payload = 400, {"error": {"message": "invalid JSON body", "type": "invalid_request_error"}}
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(payload).encode("utf-8"))

    def do_GET(self) -> None:  # noqa: N802
        self._dispatch("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._dispatch("POST")

    def log_message(self, format: str, *args: Any) -> None:
        return


def run_server(
    host: str = "127.0.0.1",
    port: int = 7612,
    registry: ModelRegistry | None = None,
    runtime: LlamaCppRuntime | None = None,
) -> None:
    Handler.api = OpenAICompatibleAPI(registry or ModelRegistry(), runtime)
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"KAOS AI endpoint listening on http://{host}:{port}/v1")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":  # pragma: no cover
    run_server()
