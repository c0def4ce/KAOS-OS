"""Model registry with checksum and licence metadata."""

from __future__ import annotations

import datetime as dt
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from kaos.connect.paths import default_config_dir

from .downloader import verify_file


def default_model_dir() -> Path:
    return Path(os.environ.get("KAOS_MODEL_DIR", "/opt/kaos/models"))


@dataclass
class ModelRecord:
    id: str
    tier: str
    filename: str
    sha256: str
    licence: str
    source_url: str
    quantization: str
    context_length: int
    licence_review: bool = False
    size_bytes: int | None = None
    installed: bool = False
    installed_path: str = ""
    added_at: str = ""
    revision: str = ""
    reviewer: str = ""
    signed_at: str = ""

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ModelRecord":
        fields = {key: value for key, value in data.items() if key in cls.__dataclass_fields__}
        return cls(**fields)


class ModelRegistry:
    def __init__(self, store_path: Path | str | None = None) -> None:
        self.store_path = Path(store_path or os.environ.get("KAOS_MODEL_REGISTRY", default_config_dir() / "models.json"))
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        self._models: dict[str, ModelRecord] = {}
        if self.store_path.exists():
            data = json.loads(self.store_path.read_text(encoding="utf-8") or "[]")
            for item in data:
                record = ModelRecord.from_dict(item)
                self._models[record.id] = record

    def _save(self) -> None:
        payload = [record.as_dict() for record in self._models.values()]
        self.store_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    def add(self, record: ModelRecord) -> ModelRecord:
        if not record.added_at:
            record.added_at = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        self._models[record.id] = record
        self._save()
        return record

    def get(self, model_id: str) -> ModelRecord | None:
        return self._models.get(model_id)

    def list(self) -> list[ModelRecord]:
        return list(self._models.values())

    def mark_installed(self, model_id: str, path: Path | str) -> ModelRecord:
        record = self.get(model_id)
        if record is None:
            raise KeyError(model_id)
        installed = Path(path)
        record.installed = True
        record.installed_path = str(installed)
        record.size_bytes = installed.stat().st_size if installed.exists() else record.size_bytes
        self._save()
        return record

    def remove(self, model_id: str) -> bool:
        return self._models.pop(model_id, None) is not None

    def verify(self, model_id: str) -> tuple[bool, str]:
        record = self.get(model_id)
        if record is None:
            return False, f"unknown model: {model_id}"
        if not record.installed or not record.installed_path:
            return False, f"model not installed: {model_id}"
        path = Path(record.installed_path)
        if not path.exists():
            return False, f"missing file: {path}"
        if not record.sha256:
            return False, f"no checksum registered for {model_id}"
        return verify_file(path, record.sha256)
