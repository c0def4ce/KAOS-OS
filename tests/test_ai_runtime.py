"""Tests for the llama.cpp wrapper, CPU fallback and VRAM preflight."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from kaos.ai.models import ModelRecord
from kaos.ai.runtime import LlamaCppRuntime, RuntimeUnavailable, check_fit


class TestLlamaCppRuntime(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        weights = Path(self.temp.name) / "tiny.gguf"
        weights.write_bytes(b"model-weights")
        self.model = ModelRecord(
            id="tiny-q4",
            tier="A",
            filename="tiny.gguf",
            sha256="abc",
            licence="Apache-2.0",
            source_url="",
            quantization="Q4_K_M",
            context_length=8192,
            installed=True,
            installed_path=str(weights),
            size_bytes=2 * 1024**3,
        )

    def _healthy_start(self, device: str = "auto") -> list[str]:
        runtime = LlamaCppRuntime(binary="/opt/kaos/bin/llama-server", port=7799)
        with (
            patch.object(runtime, "available", return_value=True),
            patch("kaos.ai.runtime.subprocess.Popen") as popen,
            patch("kaos.ai.runtime.urllib.request.urlopen") as urlopen,
        ):
            urlopen.return_value.__enter__.return_value.status = 200
            runtime.start(self.model, context_length=4096, device=device)
        self.assertIsNotNone(runtime.process)
        return popen.call_args.args[0]

    def test_start_requires_installed_model(self):
        runtime = LlamaCppRuntime(binary="llama-server")
        self.model.installed = False
        with self.assertRaisesRegex(RuntimeUnavailable, "not installed"):
            runtime.start(self.model)

    def test_start_requires_binary(self):
        runtime = LlamaCppRuntime(binary="llama-server")
        with patch.object(runtime, "available", return_value=False):
            with self.assertRaisesRegex(RuntimeUnavailable, "not found"):
                runtime.start(self.model)

    def test_start_builds_expected_command(self):
        command = self._healthy_start()
        self.assertEqual(command[:2], ["/opt/kaos/bin/llama-server", "--host"])
        self.assertIn("127.0.0.1", command)
        self.assertIn("--port", command)
        self.assertIn("7799", command)
        self.assertIn(self.model.installed_path, command)
        self.assertEqual(command[command.index("--ctx-size") + 1], "4096")
        self.assertNotIn("--device", command)

    def test_cpu_fallback_disables_gpu_devices(self):
        command = self._healthy_start(device="cpu")
        self.assertEqual(command[-2:], ["--device", "none"])

    def test_unsupported_device_is_rejected(self):
        runtime = LlamaCppRuntime(binary="llama-server")
        with self.assertRaisesRegex(RuntimeUnavailable, "unsupported device"):
            runtime.start(self.model, device="vulkan")

    def test_stop_terminates_process(self):
        runtime = LlamaCppRuntime(binary="llama-server")
        process = MagicMock()
        process.wait.return_value = 0
        runtime.process = process
        runtime.stop()
        process.terminate.assert_called_once_with()
        self.assertIsNone(runtime.process)


class TestVramPreflight(unittest.TestCase):
    def setUp(self) -> None:
        self.model = ModelRecord(
            id="tiny-q4",
            tier="A",
            filename="tiny.gguf",
            sha256="abc",
            licence="Apache-2.0",
            source_url="",
            quantization="Q4_K_M",
            context_length=8192,
            size_bytes=2 * 1024**3,
        )

    def test_fits_with_known_capacity(self):
        fits, detail = check_fit({"vram_free_bytes": 16 * 1024**3}, self.model, 8192)
        self.assertTrue(fits)
        self.assertIn("GiB available", detail)

    def test_unknown_capacity_is_refused(self):
        fits, detail = check_fit({}, self.model, 8192)
        self.assertFalse(fits)
        self.assertIn("unknown", detail)

    def test_insufficient_capacity_is_refused(self):
        fits, detail = check_fit({"vram_free_bytes": 1024**3}, self.model, 8192)
        self.assertFalse(fits)
        self.assertIn("only", detail)


if __name__ == "__main__":
    unittest.main()
