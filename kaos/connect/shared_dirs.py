"""Managed shared-directory contract from ADR-0005."""

from __future__ import annotations

import datetime as dt
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .paths import default_config_dir


@dataclass
class SharedDirectory:
    path: str
    owner: str
    case_sensitive: bool
    created_at: str
    manifest: str


class SharedDirectoryManager:
    def __init__(self, store_path: Path | str | None = None) -> None:
        self.store_path = Path(store_path or default_config_dir() / "shared-dirs.json")
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        self._entries: list[dict[str, Any]] = []
        if self.store_path.exists():
            self._entries = json.loads(self.store_path.read_text(encoding="utf-8") or "[]")

    def _save(self) -> None:
        self.store_path.write_text(json.dumps(self._entries, indent=2) + "\n", encoding="utf-8")

    def create(self, path: str | Path, owner: str, case_sensitive: bool = True) -> SharedDirectory:
        if owner not in ("linux", "windows"):
            raise ValueError("owner must be 'linux' or 'windows' (ADR-0005)")
        directory = Path(path)
        directory.mkdir(parents=True, exist_ok=True)
        manifest_path = directory / ".kaos-shared.json"
        created_at = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        record = SharedDirectory(
            path=str(directory),
            owner=owner,
            case_sensitive=case_sensitive,
            created_at=created_at,
            manifest=str(manifest_path),
        )
        manifest_path.write_text(json.dumps(asdict(record), indent=2) + "\n", encoding="utf-8")
        self._entries.append(asdict(record))
        self._save()
        return record

    def list(self) -> list[SharedDirectory]:
        return [SharedDirectory(**entry) for entry in self._entries]

    def find(self, path: str | Path) -> SharedDirectory | None:
        target = str(Path(path))
        for entry in self._entries:
            if entry["path"] == target:
                return SharedDirectory(**entry)
        return None

    def check_write(self, path: str | Path, actor: str | None = None) -> bool:
        """Acquire the advisory write lock; False means it is held or disallowed.

        ``actor`` is the side requesting the write. When supplied it must match
        the declared owner; this prevents a client on the other OS from
        acquiring the owner's lock from the KAOS CLI.
        """
        record = self.find(path)
        if record is None:
            return False
        if actor is not None and actor != record.owner:
            return False
        lock = Path(record.path) / ".kaos-lock"
        try:
            descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.write(descriptor, (actor or record.owner).encode("utf-8"))
            os.close(descriptor)
            return True
        except OSError:
            return False

    def release(self, path: str | Path, actor: str | None = None) -> bool:
        record = self.find(path)
        if record is None:
            return False
        if actor is not None and actor != record.owner:
            return False
        lock = Path(record.path) / ".kaos-lock"
        try:
            lock.unlink()
            return True
        except OSError:
            return False
