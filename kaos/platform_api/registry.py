"""In-memory registry of published services (PoC)."""

from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class ServiceRecord:
    id: str
    name: str
    port: int
    protocol: str
    bind: str
    lifetime: str
    address: str
    adapter_notes: str

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class ServiceRegistry:
    def __init__(self) -> None:
        self._services: dict[str, ServiceRecord] = {}

    def expose(self, request: dict[str, Any]) -> ServiceRecord:
        name = request["name"]
        port = int(request["port"])
        if any(service.name == name for service in self._services.values()):
            raise ValueError(f"service name already exposed: {name}")
        if any(service.port == port for service in self._services.values()):
            raise ValueError(f"port already exposed: {port}")
        bind = request["bind"]
        address = f"0.0.0.0:{port}" if bind == "lan" else f"127.0.0.1:{port}"
        record = ServiceRecord(
            id=str(uuid.uuid4()),
            name=name,
            port=port,
            protocol=request["protocol"],
            bind=bind,
            lifetime=request["lifetime"],
            address=address,
            adapter_notes="",
        )
        self._services[record.id] = record
        return record

    def get(self, service_id: str) -> ServiceRecord | None:
        return self._services.get(service_id)

    def withdraw(self, service_id: str) -> bool:
        return self._services.pop(service_id, None) is not None

    def list(self) -> list[ServiceRecord]:
        return list(self._services.values())
