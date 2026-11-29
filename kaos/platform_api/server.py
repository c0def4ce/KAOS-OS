"""Platform API v0 HTTP server (loopback only)."""

from __future__ import annotations

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

from .adapters.base import PlatformAdapter, make_adapter
from .errors import ApiError

SERVICE_ID = re.compile(r"^/v0/services/([0-9a-fA-F-]+)$")
SECRET_NAME = re.compile(r"^/v0/secrets/([a-zA-Z0-9._-]+)$")


class PlatformAPI:
    """Framework-independent router, also used directly by unit tests."""

    def __init__(self, adapter: PlatformAdapter) -> None:
        self.adapter = adapter

    def handle(self, method: str, target: str, body: Any = None) -> tuple[int, Any]:
        path = urlparse(target).path
        try:
            if method == "GET" and path == "/v0/capabilities":
                return 200, self.adapter.capabilities()
            if method == "GET" and path == "/v0/system/info":
                return 200, self.adapter.system_info()
            if method == "POST" and path == "/v0/services/expose":
                return 200, self.adapter.expose_service(body)
            if method == "GET" and path == "/v0/services":
                return 200, [record.as_dict() for record in self.adapter.registry.list()]
            if method == "GET" and (match := SERVICE_ID.match(path)):
                return 200, self.adapter.get_service(match.group(1))
            if method == "DELETE" and (match := SERVICE_ID.match(path)):
                self.adapter.withdraw_service(match.group(1))
                return 204, None
            if method == "POST" and path == "/v0/paths/translate":
                return 200, self.adapter.translate_path(body)
            if method == "GET" and path == "/v0/gpu":
                return 200, self.adapter.gpu_info()
            if method == "POST" and path == "/v0/telemetry/events":
                self.adapter.submit_telemetry(body)
                return 202, {"accepted": True}
            if method == "GET" and (match := SECRET_NAME.match(path)):
                return 200, self.adapter.get_secret(match.group(1))
            if method == "POST" and (match := SECRET_NAME.match(path)):
                self.adapter.put_secret(match.group(1), body)
                return 204, None
            if method == "DELETE" and (match := SECRET_NAME.match(path)):
                self.adapter.delete_secret(match.group(1))
                return 204, None

            return 404, ApiError("not_found", f"no route: {method} {path}").as_dict()
        except ApiError as error:
            return error.status, error.as_dict()
        except (KeyError, TypeError, ValueError) as error:
            return 400, ApiError("invalid_request", str(error)).as_dict()
        except Exception as error:  # pragma: no cover - defensive boundary
            return 500, ApiError("adapter_error", str(error)).as_dict()


class Handler(BaseHTTPRequestHandler):
    api: PlatformAPI

    def _body(self) -> Any:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length == 0:
            return None
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def _dispatch(self, method: str) -> None:
        try:
            status, payload = self.api.handle(method, self.path, self._body())
        except json.JSONDecodeError:
            status, payload = 400, ApiError("invalid_request", "invalid JSON body").as_dict()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        if status != 204:
            self.wfile.write(json.dumps(payload).encode("utf-8"))

    def do_GET(self) -> None:  # noqa: N802
        self._dispatch("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._dispatch("POST")

    def do_DELETE(self) -> None:  # noqa: N802
        self._dispatch("DELETE")

    def log_message(self, format: str, *args: Any) -> None:
        return


def run_server(host: str = "127.0.0.1", port: int = 7610, adapter: PlatformAdapter | None = None) -> None:
    Handler.api = PlatformAPI(adapter or make_adapter())
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"KAOS Platform API v0 listening on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":  # pragma: no cover
    run_server()
