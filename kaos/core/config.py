"""KAOS Core user configuration."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from kaos.connect.paths import default_config_dir


@dataclass
class KAOSConfig:
    adapter: str = "auto"
    model_dir: str = "/opt/kaos/models"
    shared_dirs_file: str = ""
    telemetry: bool = False
    api_url: str = "http://127.0.0.1:7610"


def config_path() -> Path:
    return Path(os.environ.get("KAOS_CONFIG", default_config_dir() / "config.json"))


def load_config() -> KAOSConfig:
    path = config_path()
    if not path.exists():
        return KAOSConfig()
    data = json.loads(path.read_text(encoding="utf-8") or "{}")
    config = KAOSConfig()
    for key, value in data.items():
        if hasattr(config, key):
            setattr(config, key, value)
    return config


def save_config(config: KAOSConfig) -> Path:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(config), indent=2) + "\n", encoding="utf-8")
    return path
