"""Path translation for the WSL and native adapters."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path


def win32_to_posix(path: str) -> str:
    """Approximate wslpath -u without invoking Windows tools."""
    value = path.replace("\\", "/")
    if len(value) >= 2 and value[1] == ":":
        drive = value[0].lower()
        rest = value[2:].lstrip("/")
        return f"/mnt/{drive}/{rest}".rstrip("/")
    return value


def posix_to_win32(path: str) -> str:
    """Approximate wslpath -w without invoking Windows tools."""
    if path.startswith("/mnt/") and len(path) > 5:
        drive, rest = path[5], path[6:]
        return f"{drive.upper()}:\\" + rest.replace("/", "\\")
    return ("C:" + path).replace("/", "\\")


def translate(path: str, direction: str, adapter: str) -> tuple[str, str]:
    """Return (translated_path, adapter_notes)."""
    if adapter == "native":
        return str(Path(path)), "native identity mapping"

    flag = "-u" if direction == "win32->posix" else "-w"
    try:
        result = subprocess.run(
            ["wslpath", flag, path],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
        return result.stdout.strip(), "wslpath translation"
    except (OSError, subprocess.SubprocessError):
        if direction == "win32->posix":
            return win32_to_posix(path), "fallback Win32-to-POSIX mapping"
        return posix_to_win32(path), "fallback POSIX-to-Win32 mapping"


def default_config_dir() -> Path:
    return Path(os.environ.get("KAOS_CONFIG_DIR", Path.home() / ".config" / "kaos"))
