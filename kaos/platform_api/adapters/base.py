"""Common adapter behaviour for Platform API v0."""

from __future__ import annotations

import os
import shutil
import subprocess
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from kaos.platform import detect_adapter, kernel_release, read_os_release
from kaos.versions import version_at_least

from ..errors import ApiError
from ..registry import ServiceRegistry
from ..secrets import SecretStore

DOMAINS = ["system", "services", "paths", "gpu", "secrets", "telemetry"]


def run_cmd(args: list[str]) -> str:
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=5, check=False)
        return "\n".join(part for part in (result.stdout, result.stderr) if part)
    except (OSError, subprocess.SubprocessError):
        return ""


def validate(request: Any, required: list[str]) -> dict[str, Any]:
    if not isinstance(request, dict):
        raise ApiError("invalid_request", "request body must be a JSON object")
    missing = [key for key in required if key not in request]
    if missing:
        raise ApiError("invalid_request", f"missing field(s): {', '.join(missing)}")
    return request


class PlatformAdapter(ABC):
    kind = "base"

    def __init__(self, registry: ServiceRegistry, secrets: SecretStore) -> None:
        self.registry = registry
        self.secrets = secrets

    def _platform_versions(self) -> tuple[str, str]:
        return "", ""

    def _desktop_session(self) -> str | None:
        return "wslg-app" if self.kind == "wsl" else "kaos-shell"

    @abstractmethod
    def _service_notes(self, request: dict[str, Any]) -> str:
        raise NotImplementedError

    def capabilities(self) -> dict[str, Any]:
        wsl_build, windows_build = self._platform_versions()
        return {
            "api_version": "0.1.0",
            "adapter": {
                "id": self.kind,
                "kind": self.kind,
                "wsl_build": wsl_build or None,
                "windows_build": windows_build or None,
                "host_os_release": read_os_release() or os.environ.get("KAOS_OS_RELEASE") or None,
            },
            "domains": DOMAINS,
            "limits": {"max_services": 64},
            "notes": "Phase 1 PoC adapter",
        }

    def system_info(self) -> dict[str, Any]:
        wsl_build, windows_build = self._platform_versions()
        return {
            "os_release": read_os_release() or os.environ.get("KAOS_OS_RELEASE", "unknown"),
            "kernel_release": kernel_release(),
            "adapter_kind": self.kind,
            "wsl_build": wsl_build or None,
            "windows_build": windows_build or None,
            "desktop_session": self._desktop_session(),
        }

    def expose_service(self, request: Any) -> dict[str, Any]:
        body = validate(
            request, ["name", "port", "protocol", "bind", "lifetime"]
        )
        if body["protocol"] not in ("tcp", "udp"):
            raise ApiError("invalid_request", "protocol must be tcp or udp")
        if body["bind"] not in ("loopback", "lan"):
            raise ApiError("invalid_request", "bind must be loopback or lan")
        if body["lifetime"] not in ("transient", "persistent"):
            raise ApiError("invalid_request", "lifetime must be transient or persistent")
        try:
            record = self.registry.expose(body)
        except ValueError as error:
            code = "conflict" if "already" in str(error) else "invalid_request"
            raise ApiError(code, str(error)) from error
        record.adapter_notes = self._service_notes(body)
        return record.as_dict()

    def get_service(self, service_id: str) -> dict[str, Any]:
        record = self.registry.get(service_id)
        if record is None:
            raise ApiError("not_found", f"unknown service: {service_id}")
        return record.as_dict()

    def withdraw_service(self, service_id: str) -> bool:
        if not self.registry.withdraw(service_id):
            raise ApiError("not_found", f"unknown service: {service_id}")
        return True

    def translate_path(self, request: Any) -> dict[str, str]:
        from kaos.connect.paths import translate

        body = validate(request, ["path", "direction"])
        if body["direction"] not in ("win32->posix", "posix->win32"):
            raise ApiError("invalid_request", "invalid translation direction")
        translated, notes = translate(body["path"], body["direction"], self.kind)
        return {"path": translated, "adapter_notes": notes}

    def gpu_info(self) -> dict[str, Any]:
        rocm = os.environ.get("KAOS_ROCM_VERSION", "")
        adrenalin = os.environ.get("KAOS_ADRENALIN_VERSION", "")
        arch = os.environ.get("KAOS_GPU_ARCH", "")

        info = run_cmd(["rocminfo"]) if shutil.which("rocminfo") else ""
        if not arch and info:
            import re

            match = re.search(r"gfx[0-9a-fA-F]+", info)
            arch = match.group(0) if match else ""
        if not rocm:
            for candidate in ("/opt/rocm/.info/version", "/opt/rocm/version"):
                path = Path(candidate)
                if path.exists():
                    import re

                    match = re.search(r"\b\d+\.\d+\.\d+\b", path.read_text(errors="ignore"))
                    if match:
                        rocm = match.group(0)
                        break

        supported = (
            version_at_least(rocm, "10.2.0")
            and arch == "gfx1200"
            and (self.kind != "wsl" or version_at_least(adrenalin, "26.11.2"))
        )
        return {
            "adapter_kind": self.kind,
            "backend": "hip" if rocm else "none",
            "devices": [{"id": "0", "name": "Radeon RX 9060 XT", "architecture": arch or None, "vram_total_bytes": 16 * 1024**3}],
            "vram_total_bytes": 16 * 1024**3,
            "driver_versions": {"rocm": rocm, "adrenalin": adrenalin or None},
            "supported": supported,
            "notes": "Pinned stack: Ubuntu 26.04.1 / WSL 2.4.4+ / Windows 25H2 / ROCm 10.2.0 / Adrenalin 26.11.2",
        }

    def get_secret(self, name: str) -> dict[str, str]:
        return {"name": name, "value": self.secrets.get(name)}

    def put_secret(self, name: str, request: Any) -> None:
        body = validate(request, ["value"])
        self.secrets.put(name, body["value"])

    def delete_secret(self, name: str) -> None:
        self.secrets.delete(name)

    def submit_telemetry(self, event: Any) -> None:
        validate(event, ["name", "timestamp"])
        raise ApiError(
            "telemetry_disabled",
            "telemetry is disabled by default in KAOS",
            "Enable telemetry in KAOS Core settings first",
        )

    def licence_gate(self) -> dict[str, Any]:
        model_dir = Path(os.environ.get("KAOS_MODEL_DIR", "/opt/kaos/models"))
        weights = []
        if model_dir.is_dir():
            weights = [str(path) for path in list(model_dir.rglob("*.gguf")) + list(model_dir.rglob("*.bin"))]
        reviewed = Path("/etc/kaos/model-licence-review").exists() or os.environ.get("KAOS_LICENCE_REVIEW") == "1"
        return {
            "has_bundled_weights": bool(weights),
            "licence_review": reviewed,
            "models": weights,
            "pass": not weights or reviewed,
        }


def make_adapter(kind: str | None = None) -> PlatformAdapter:
    from .native import NativeAdapter
    from .wsl import WslAdapter

    selected = (kind or detect_adapter()).lower()
    registry = ServiceRegistry()
    secrets = SecretStore(Path(os.environ.get("KAOS_SECRET_STORE", "/tmp/kaos-secrets.json")))
    if selected == "wsl":
        return WslAdapter(registry, secrets)
    return NativeAdapter(registry, secrets)
