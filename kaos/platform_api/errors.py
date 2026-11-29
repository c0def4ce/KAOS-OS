"""Shared error model for Platform API v0."""

from __future__ import annotations

STATUS_BY_CODE = {
    "capability_unavailable": 404,
    "invalid_request": 400,
    "not_found": 404,
    "conflict": 409,
    "precondition_failed": 412,
    "adapter_error": 500,
    "telemetry_disabled": 403,
}


class ApiError(Exception):
    def __init__(self, code: str, message: str, hint: str = "") -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint
        self.status = STATUS_BY_CODE.get(code, 400)

    def as_dict(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message, "hint": self.hint}
