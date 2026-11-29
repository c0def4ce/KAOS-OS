"""OpenAI-compatible local endpoint backed by the KAOS model registry."""

from __future__ import annotations

import re
from typing import Any

from .models import ModelRegistry
from .runtime import LlamaCppRuntime

MODEL_ID = re.compile(r"^/v1/models/([^/]+)$")


class AiApiError(Exception):
    def __init__(self, message: str, code: str = "invalid_request_error", status: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status

    def as_dict(self) -> dict[str, Any]:
        return {"error": {"message": self.message, "type": self.code, "code": self.code}}


class OpenAICompatibleAPI:
    def __init__(
        self,
        registry: ModelRegistry,
        runtime: LlamaCppRuntime | Any = None,
        gpu: dict | None = None,
    ) -> None:
        self.registry = registry
        self.runtime = runtime
        self.gpu = gpu or {}

    def _model_document(self, record) -> dict[str, Any]:
        return {
            "id": record.id,
            "object": "model",
            "owned_by": "kaos",
            "meta": {
                "tier": record.tier,
                "quantization": record.quantization,
                "context_length": record.context_length,
                "licence": record.licence,
                "licence_review": record.licence_review,
                "size_bytes": record.size_bytes,
                "revision": getattr(record, "revision", ""),
                "reviewer": getattr(record, "reviewer", ""),
            },
        }

    def _installed(self, model_id: str):
        record = self.registry.get(model_id)
        if record is None:
            raise AiApiError(f"unknown model: {model_id}", "model_not_found", 404)
        if not record.installed:
            raise AiApiError(f"model not installed: {model_id}", "model_not_installed", 409)
        return record

    def _require_runtime(self):
        if self.runtime is None:
            raise AiApiError("no inference runtime is loaded", "runtime_unavailable", 503)
        return self.runtime

    def handle(self, method: str, target: str, body: Any = None) -> tuple[int, Any]:
        path = target.split("?", 1)[0]
        try:
            if method == "GET" and path == "/v1/models":
                records = [record for record in self.registry.list() if record.installed]
                return 200, {"object": "list", "data": [self._model_document(r) for r in records]}
            if method == "GET" and (match := MODEL_ID.match(path)):
                return 200, self._model_document(self._installed(match.group(1)))
            if method == "GET" and path == "/v1/health":
                running = bool(getattr(self.runtime, "process", None))
                return 200, {"status": "ok", "runtime_loaded": self.runtime is not None, "running": running}
            if method == "POST" and path in ("/v1/chat/completions", "/v1/completions"):
                if not isinstance(body, dict):
                    raise AiApiError("request body must be a JSON object")
                model_id = body.get("model")
                if not model_id:
                    raise AiApiError("missing field: model")
                self._installed(model_id)
                if path.endswith("chat/completions") and not isinstance(body.get("messages"), list):
                    raise AiApiError("chat completions require a messages array")
                if path.endswith("/completions") and not path.endswith("chat/completions") and "prompt" not in body:
                    raise AiApiError("completions require a prompt")
                runtime = self._require_runtime()
                if path.endswith("chat/completions"):
                    return 200, runtime.chat(body)
                return 200, runtime.completions(body)
            return 404, AiApiError(f"no route: {method} {path}", "not_found", 404).as_dict()
        except AiApiError as error:
            return error.status, error.as_dict()
        except Exception as error:  # pragma: no cover - defensive boundary
            return 500, AiApiError(str(error), "internal_error", 500).as_dict()
