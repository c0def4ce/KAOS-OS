"""WSL adapter for Platform API v0."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from .base import PlatformAdapter, run_cmd


def detect_wslg_session() -> str | None:
    """Return ``wslg-app`` when WSLg display sockets are actually available."""
    display = os.environ.get("DISPLAY", "")
    wayland = os.environ.get("WAYLAND_DISPLAY", "")
    if not display and not wayland:
        return None

    candidates = [Path("/tmp/.X11-unix")]
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR", "")
    if wayland and runtime_dir:
        candidates.append(Path(runtime_dir) / wayland)
    return "wslg-app" if any(path.exists() for path in candidates) else None


class WslAdapter(PlatformAdapter):
    kind = "wsl"

    def _platform_versions(self) -> tuple[str, str]:
        wsl_build = os.environ.get("KAOS_WSL_BUILD", "")
        if not wsl_build:
            output = run_cmd(["wsl.exe", "--version"])
            match = re.search(r"WSL version:\s*([0-9.]+)", output)
            wsl_build = match.group(1) if match else ""

        windows_build = os.environ.get("KAOS_WINDOWS_BUILD", "")
        if not windows_build:
            command = (
                "(Get-ItemProperty "
                "'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion').DisplayVersion"
            )
            output = run_cmd(["powershell.exe", "-NoProfile", "-Command", command])
            windows_build = output.strip().splitlines()[0].strip() if output.strip() else ""
        return wsl_build, windows_build

    def _desktop_session(self) -> str | None:
        return detect_wslg_session()

    def _service_notes(self, request: dict[str, Any]) -> str:
        if request["bind"] == "lan":
            return "WSL mirrored networking + Hyper-V firewall rule (not applied in PoC)"
        return "WSL localhost forwarding (NAT); no firewall change"
