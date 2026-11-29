"""Platform detection helpers."""

from __future__ import annotations

import os
import platform
from pathlib import Path


def read_os_release() -> str:
    for candidate in ("/etc/os-release", "/usr/lib/os-release"):
        path = Path(candidate)
        if not path.exists():
            continue
        values: dict[str, str] = {}
        for line in path.read_text(errors="ignore").splitlines():
            if "=" in line and not line.startswith("#"):
                key, _, value = line.partition("=")
                values[key] = value.strip().strip('"')
        return values.get("VERSION_ID", "")
    return ""


def detect_adapter() -> str:
    override = os.environ.get("KAOS_ADAPTER", "").lower()
    if override in ("wsl", "native"):
        return override
    version_text = ""
    proc_version = Path("/proc/version")
    if proc_version.exists():
        version_text = proc_version.read_text(errors="ignore").lower()
    if "microsoft" in version_text or "wsl" in version_text or os.environ.get("WSL_DISTRO_NAME"):
        return "wsl"
    return "native"


def kernel_release() -> str:
    return platform.release()
