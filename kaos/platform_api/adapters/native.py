"""Native Linux adapter for Platform API v0."""

from __future__ import annotations

from typing import Any

from .base import PlatformAdapter


class NativeAdapter(PlatformAdapter):
    kind = "native"

    def _platform_versions(self) -> tuple[str, str]:
        return "", ""

    def _service_notes(self, request: dict[str, Any]) -> str:
        if request["bind"] == "lan":
            return "systemd socket/unit + ufw rule (not applied in PoC)"
        return "systemd unit on loopback; no firewall change"
