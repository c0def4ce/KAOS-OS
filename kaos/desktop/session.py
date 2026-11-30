"""Desktop application catalog and adapter-aware session contract.

WSLg integrates individual Linux applications into the Windows desktop; it
does not provide a full desktop session (ADR-0001). The native adapter runs
the same applications plus native full sessions: the validated Qt/KF6 shell
and the planned upstream Plasma session (ADR-0010).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_APPS = Path(__file__).with_name("apps.json")


class SessionError(Exception):
    pass


@dataclass(frozen=True)
class DesktopApp:
    id: str
    name: str
    command: tuple[str, ...]
    wslg_supported: bool
    notes: str = ""
    full_session: bool = False

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DesktopApp":
        return cls(
            id=data["id"],
            name=data["name"],
            command=tuple(data["command"]),
            wslg_supported=bool(data.get("wslg_supported", False)),
            notes=data.get("notes", ""),
            full_session=bool(data.get("full_session", False)),
        )


class AppCatalog:
    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path or os.environ.get("KAOS_DESKTOP_APPS", DEFAULT_APPS))
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.version = data.get("version", "0")
        self._apps = {item["id"]: DesktopApp.from_dict(item) for item in data.get("apps", [])}

    def list(self) -> list[DesktopApp]:
        return list(self._apps.values())

    def get(self, app_id: str) -> DesktopApp | None:
        return self._apps.get(app_id)


def launch_plan(app: DesktopApp, adapter: str) -> tuple[list[str], str]:
    """Return (command, notes) without launching anything."""
    if adapter not in ("wsl", "native"):
        raise SessionError(f"unknown adapter: {adapter}")
    if not app.command or not all(
        isinstance(part, str) and part for part in app.command
    ):
        raise SessionError(f"{app.id}: command must be a non-empty argv list")

    if adapter == "wsl":
        if not app.wslg_supported:
            raise SessionError(
                f"{app.id} requires a full desktop session; WSLg provides apps only (ADR-0001)"
            )
        notes = (
            "WSLg app integration: one Linux window on the Windows desktop; "
            "no KAOS shell session"
        )
    elif app.full_session:
        from .licensing import validate as validate_licences

        issues, _ = validate_licences()
        if issues:
            raise SessionError(f"desktop licence gate failed: {issues[0]}")
        notes = "native KAOS session; ADR-0007/ADR-0009 licence gate passed"
    else:
        notes = "native KAOS session; Qt/KDE libraries must pass ADR-0007"
    return list(app.command), f"{notes}. {app.notes}".strip()


def launch(app: DesktopApp, adapter: str, execute: bool = False) -> tuple[list[str], str]:
    """Build a launch plan and, only when explicitly asked, start the app."""
    command, notes = launch_plan(app, adapter)
    if execute:
        if shutil.which(command[0]) is None:
            raise SessionError(f"executable not found: {command[0]}")
        if adapter == "native" and app.full_session:
            from .packaging import PackageManifestError, require_release_ready

            try:
                require_release_ready(app.id)
            except PackageManifestError as error:
                raise SessionError(str(error)) from error
        subprocess.Popen(command)
    return command, notes
