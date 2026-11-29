"""Tests for Platform API v0 routing and the native adapter."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from kaos.platform_api.adapters.native import NativeAdapter
from kaos.platform_api.adapters.wsl import WslAdapter, detect_wslg_session
from kaos.platform_api.registry import ServiceRegistry
from kaos.platform_api.secrets import SecretStore
from kaos.platform_api.server import PlatformAPI


class TestPlatformAPI(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        store = SecretStore(Path(self.temp.name) / "secrets.json")
        self.adapter = NativeAdapter(ServiceRegistry(), store)
        self.api = PlatformAPI(self.adapter)

    def test_capabilities(self):
        status, payload = self.api.handle("GET", "/v0/capabilities")
        self.assertEqual(status, 200)
        self.assertEqual(payload["api_version"], "0.1.0")
        self.assertEqual(payload["adapter"]["kind"], "native")
        self.assertIn("services", payload["domains"])

    def test_system_info(self):
        status, payload = self.api.handle("GET", "/v0/system/info")
        self.assertEqual(status, 200)
        self.assertEqual(payload["adapter_kind"], "native")
        self.assertEqual(payload["desktop_session"], "kaos-shell")

    def test_expose_get_withdraw(self):
        request = {
            "name": "kaos-ai",
            "port": 7611,
            "protocol": "tcp",
            "bind": "loopback",
            "lifetime": "transient",
        }
        status, service = self.api.handle("POST", "/v0/services/expose", request)
        self.assertEqual(status, 200)
        self.assertEqual(service["address"], "127.0.0.1:7611")
        self.assertIn("systemd", service["adapter_notes"])

        status, fetched = self.api.handle("GET", f"/v0/services/{service['id']}")
        self.assertEqual(status, 200)
        self.assertEqual(fetched["name"], "kaos-ai")

        status, _ = self.api.handle("DELETE", f"/v0/services/{service['id']}")
        self.assertEqual(status, 204)
        status, _ = self.api.handle("GET", f"/v0/services/{service['id']}")
        self.assertEqual(status, 404)

    def test_lan_bind_address(self):
        request = {
            "name": "kaos-web",
            "port": 8080,
            "protocol": "tcp",
            "bind": "lan",
            "lifetime": "persistent",
        }
        status, service = self.api.handle("POST", "/v0/services/expose", request)
        self.assertEqual(status, 200)
        self.assertEqual(service["address"], "0.0.0.0:8080")
        self.assertIn("ufw", service["adapter_notes"])

    def test_duplicate_name_conflict(self):
        request = {
            "name": "dup",
            "port": 9000,
            "protocol": "tcp",
            "bind": "loopback",
            "lifetime": "transient",
        }
        self.api.handle("POST", "/v0/services/expose", request)
        status, payload = self.api.handle("POST", "/v0/services/expose", request)
        self.assertEqual(status, 409)
        self.assertEqual(payload["code"], "conflict")

    def test_path_translation(self):
        status, payload = self.api.handle(
            "POST",
            "/v0/paths/translate",
            {"path": "/tmp/kaos", "direction": "posix->win32"},
        )
        self.assertEqual(status, 200)
        self.assertIn("identity", payload["adapter_notes"])

    def test_secret_roundtrip(self):
        status, _ = self.api.handle("POST", "/v0/secrets/demo", {"value": "s3cr3t"})
        self.assertEqual(status, 204)
        status, payload = self.api.handle("GET", "/v0/secrets/demo")
        self.assertEqual(status, 200)
        self.assertEqual(payload["value"], "s3cr3t")
        status, _ = self.api.handle("DELETE", "/v0/secrets/demo")
        self.assertEqual(status, 204)
        status, _ = self.api.handle("GET", "/v0/secrets/demo")
        self.assertEqual(status, 404)

    def test_telemetry_disabled(self):
        status, payload = self.api.handle(
            "POST",
            "/v0/telemetry/events",
            {"name": "kaos.start", "timestamp": "2026-11-29T00:00:00Z"},
        )
        self.assertEqual(status, 403)
        self.assertEqual(payload["code"], "telemetry_disabled")

    def test_invalid_request(self):
        status, payload = self.api.handle("POST", "/v0/services/expose", {"name": "x"})
        self.assertEqual(status, 400)
        self.assertEqual(payload["code"], "invalid_request")

    def test_unknown_route(self):
        status, payload = self.api.handle("GET", "/v0/nope")
        self.assertEqual(status, 404)
        self.assertEqual(payload["code"], "not_found")

    def test_gpu_document(self):
        status, payload = self.api.handle("GET", "/v0/gpu")
        self.assertEqual(status, 200)
        self.assertIsInstance(payload["supported"], bool)
        self.assertIn("driver_versions", payload)

    def test_gpu_document_detects_pinned_rocm(self):
        with (
            patch.dict(os.environ, {"KAOS_ADRENALIN_VERSION": "26.11.2"}),
            patch(
                "kaos.platform_api.adapters.base.detect_rocm_version",
                return_value="10.2.0",
            ),
            patch(
                "kaos.platform_api.adapters.base.detect_gpu_arch",
                return_value="gfx1200",
            ),
        ):
            status, payload = self.api.handle("GET", "/v0/gpu")
        self.assertEqual(status, 200)
        self.assertEqual(payload["backend"], "hip")
        self.assertEqual(payload["driver_versions"]["rocm"], "10.2.0")
        self.assertEqual(payload["devices"][0]["architecture"], "gfx1200")
        self.assertTrue(payload["supported"])

    def test_licence_gate(self):
        model_dir = Path(self.temp.name) / "models"
        model_dir.mkdir()
        (model_dir / "tiny.gguf").write_bytes(b"not-a-real-model")
        with patch.dict(
            os.environ,
            {"KAOS_MODEL_DIR": str(model_dir), "KAOS_LICENCE_REVIEW": ""},
        ):
            result = self.adapter.licence_gate()
            self.assertFalse(result["pass"])
        with patch.dict(
            os.environ,
            {"KAOS_MODEL_DIR": str(model_dir), "KAOS_LICENCE_REVIEW": "1"},
        ):
            result = self.adapter.licence_gate()
            self.assertTrue(result["pass"])


class TestWslDesktopSession(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.adapter = WslAdapter(
            ServiceRegistry(), SecretStore(Path(self.temp.name) / "secrets.json")
        )

    def test_wslg_detected_from_display_and_socket(self):
        env = {
            "DISPLAY": ":0",
            "WAYLAND_DISPLAY": "wayland-0",
            "XDG_RUNTIME_DIR": "/run/user/1000",
            "KAOS_OS_RELEASE": "26.04.1",
            "KAOS_WSL_BUILD": "3.0.5.0",
            "KAOS_WINDOWS_BUILD": "26H2",
        }
        with patch.dict(os.environ, env), patch(
            "kaos.platform_api.adapters.wsl.Path.exists", return_value=True
        ), patch(
            "kaos.platform_api.adapters.base.read_os_release", return_value="26.04.1"
        ):
            self.assertEqual(detect_wslg_session(), "wslg-app")
            self.assertEqual(self.adapter.system_info()["desktop_session"], "wslg-app")

    def test_wslg_absent_without_display(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(detect_wslg_session())

    def test_wslg_absent_without_socket(self):
        with patch.dict(os.environ, {"DISPLAY": ":0"}), patch(
            "kaos.platform_api.adapters.wsl.Path.exists", return_value=False
        ):
            self.assertIsNone(detect_wslg_session())


if __name__ == "__main__":
    unittest.main()
