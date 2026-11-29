"""File-backed secret store for the PoC.

This is a placeholder for Windows Credential Manager (WSL adapter) and the
desktop keyring (native adapter). Do not use it for production secrets.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from .errors import ApiError


class SecretStore:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._values: dict[str, str] = {}
        if self.path.exists():
            self._values = json.loads(self.path.read_text(encoding="utf-8") or "{}")

    def _save(self) -> None:
        self.path.write_text(json.dumps(self._values, indent=2), encoding="utf-8")
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass

    def get(self, name: str) -> str:
        if name not in self._values:
            raise ApiError("not_found", f"unknown secret: {name}")
        return self._values[name]

    def put(self, name: str, value: str) -> None:
        self._values[name] = value
        self._save()

    def delete(self, name: str) -> None:
        if name not in self._values:
            raise ApiError("not_found", f"unknown secret: {name}")
        del self._values[name]
        self._save()
