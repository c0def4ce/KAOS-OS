"""Tests for the OpenAI-compatible KAOS AI endpoint."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from kaos.ai.api import OpenAICompatibleAPI
from kaos.ai.models import ModelRecord, ModelRegistry


class FakeRuntime:
    def __init__(self):
        self.process = object()
        self.chat_calls = []
        self.completion_calls = []

    def chat(self, payload):
        self.chat_calls.append(payload)
        return {"id": "chatcmpl-test", "choices": [{"message": {"role": "assistant", "content": "ok"}}]}

    def completions(self, payload):
        self.completion_calls.append(payload)
        return {"id": "cmpl-test", "choices": [{"text": "ok"}]}


class TestAiApi(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Path(self.temp.name) / "models.json"
        self.registry = ModelRegistry(self.store)
        self.model_path = Path(self.temp.name) / "tiny.gguf"
        self.model_path.write_bytes(b"weights")
        self.registry.add(
            ModelRecord(
                id="tiny-q4",
                tier="A",
                filename="tiny.gguf",
                sha256="abc",
                licence="Apache-2.0",
                source_url="",
                quantization="Q4_K_M",
                context_length=8192,
                installed=True,
                installed_path=str(self.model_path),
                size_bytes=7,
            )
        )
        self.runtime = FakeRuntime()
        self.api = OpenAICompatibleAPI(self.registry, self.runtime)

    def test_list_models(self):
        status, payload = self.api.handle("GET", "/v1/models")
        self.assertEqual(status, 200)
        self.assertEqual(payload["data"][0]["id"], "tiny-q4")
        self.assertEqual(payload["data"][0]["meta"]["tier"], "A")

    def test_get_model(self):
        status, payload = self.api.handle("GET", "/v1/models/tiny-q4")
        self.assertEqual(status, 200)
        self.assertEqual(payload["owned_by"], "kaos")

    def test_chat_completion(self):
        request = {
            "model": "tiny-q4",
            "messages": [{"role": "user", "content": "hello"}],
        }
        status, payload = self.api.handle("POST", "/v1/chat/completions", request)
        self.assertEqual(status, 200)
        self.assertEqual(payload["choices"][0]["message"]["content"], "ok")
        self.assertEqual(len(self.runtime.chat_calls), 1)

    def test_completion(self):
        status, payload = self.api.handle(
            "POST", "/v1/completions", {"model": "tiny-q4", "prompt": "hi"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["choices"][0]["text"], "ok")

    def test_chat_requires_messages(self):
        status, payload = self.api.handle("POST", "/v1/chat/completions", {"model": "tiny-q4"})
        self.assertEqual(status, 400)
        self.assertIn("messages", payload["error"]["message"])

    def test_unknown_model(self):
        status, payload = self.api.handle(
            "POST",
            "/v1/chat/completions",
            {"model": "missing", "messages": []},
        )
        self.assertEqual(status, 404)
        self.assertEqual(payload["error"]["code"], "model_not_found")

    def test_health(self):
        status, payload = self.api.handle("GET", "/v1/health")
        self.assertEqual(status, 200)
        self.assertTrue(payload["running"])


if __name__ == "__main__":
    unittest.main()
