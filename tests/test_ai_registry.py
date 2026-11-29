"""Tests for the KAOS AI model registry."""

from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from kaos.ai.models import ModelRecord, ModelRegistry


def checksum(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class TestModelRegistry(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Path(self.temp.name) / "models.json"
        self.registry = ModelRegistry(self.store)
        self.weights = Path(self.temp.name) / "tiny.gguf"
        self.weights.write_bytes(b"model-weights")
        self.record = ModelRecord(
            id="tiny-q4",
            tier="A",
            filename="tiny.gguf",
            sha256=checksum(b"model-weights"),
            licence="Apache-2.0",
            source_url="",
            quantization="Q4_K_M",
            context_length=8192,
        )

    def test_add_get_list(self):
        self.registry.add(self.record)
        self.assertEqual(self.registry.get("tiny-q4").tier, "A")
        self.assertEqual([record.id for record in self.registry.list()], ["tiny-q4"])
        self.assertEqual(self.registry.get("missing"), None)

    def test_mark_installed_and_verify(self):
        self.registry.add(self.record)
        self.registry.mark_installed("tiny-q4", self.weights)
        valid, detail = self.registry.verify("tiny-q4")
        self.assertTrue(valid)
        self.assertIn("checksum OK", detail)

    def test_verify_bad_checksum(self):
        bad = ModelRecord(
            id="bad",
            tier="A",
            filename="bad.gguf",
            sha256=checksum(b"different"),
            licence="Apache-2.0",
            source_url="",
            quantization="Q4_K_M",
            context_length=4096,
        )
        self.registry.add(bad)
        self.registry.mark_installed("bad", self.weights)
        valid, detail = self.registry.verify("bad")
        self.assertFalse(valid)
        self.assertIn("checksum mismatch", detail)

    def test_verify_unknown_model(self):
        valid, detail = self.registry.verify("missing")
        self.assertFalse(valid)
        self.assertIn("unknown model", detail)

    def test_remove(self):
        self.registry.add(self.record)
        self.assertTrue(self.registry.remove("tiny-q4"))
        self.assertFalse(self.registry.remove("tiny-q4"))

    def test_persistence(self):
        self.registry.add(self.record)
        reloaded = ModelRegistry(self.store)
        self.assertEqual(reloaded.get("tiny-q4").licence, "Apache-2.0")


if __name__ == "__main__":
    unittest.main()
