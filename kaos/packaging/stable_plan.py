"""Machine-checkable stable v1.0.0 capability plan.

The plan records intended directions from local design notes. It deliberately
does not treat those notes as bundled release evidence, and it fails closed if
a plane claims validation before an end-to-end case exists.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PLAN = ROOT / "docs" / "release" / "stable-v1-plan.json"

VALID_ADAPTERS = frozenset({"wsl", "native"})
VALID_HORIZONS = frozenset({"v1.0.0", "post-1.0"})
VALID_STATUSES = frozenset({"planned", "partial", "validated"})
NATIVE_ONLY_PLANES = frozenset(
    {
        "installer-calamares",
        "plasma-desktop",
        "first-boot-services",
        "media-codecs",
        "server-hub",
        "universal-installer-compatibility",
        "application-installer-framework",
    }
)
ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class StablePlanError(Exception):
    """A stable capability plan is missing, malformed or inconsistent."""


def plan_path(path: Path | str | None = None) -> Path:
    return Path(path or os.environ.get("KAOS_STABLE_PLAN", DEFAULT_PLAN))


def load(path: Path | str | None = None) -> dict[str, Any]:
    source = plan_path(path)
    if not source.is_file():
        raise StablePlanError(f"stable capability plan not found: {source}")
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeError) as error:
        raise StablePlanError(f"{source}: invalid JSON: {error}") from error
    if not isinstance(data, dict):
        raise StablePlanError(f"{source}: top level must be an object")
    return data


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list) or not value:
        return []
    return [item for item in value if isinstance(item, str) and item.strip()]


def validate(path: Path | str | None = None) -> tuple[list[str], dict[str, Any] | None]:
    """Return (issues, plan). Any issue blocks the plan from being trusted."""
    try:
        document = load(path)
    except StablePlanError as error:
        return [str(error)], None

    issues: list[str] = []
    if not str(document.get("version", "")):
        issues.append("stable plan version is required")
    if document.get("policy") != "ADR-0003":
        issues.append(f"stable plan policy must be ADR-0003, got {document.get('policy')!r}")
    if document.get("status") not in ("planned", "active"):
        issues.append(f"invalid stable plan status: {document.get('status')!r}")
    ready = document.get("release_ready")
    if not isinstance(ready, bool):
        issues.append("stable plan release_ready must be a boolean")

    planes = document.get("planes")
    if not isinstance(planes, list) or not planes:
        issues.append("stable plan must contain planes")
        return issues, document

    seen: set[str] = set()
    for index, plane in enumerate(planes):
        label = f"planes[{index}]"
        if not isinstance(plane, dict):
            issues.append(f"{label} must be an object")
            continue
        plane_id = str(plane.get("id", ""))
        if not ID_RE.fullmatch(plane_id):
            issues.append(f"{label}: invalid id {plane_id!r}")
        elif plane_id in seen:
            issues.append(f"duplicate stable plane: {plane_id}")
        seen.add(plane_id)

        if str(plane.get("title", "")).strip() == "":
            issues.append(f"{plane_id}: title is required")
        if plane.get("horizon") not in VALID_HORIZONS:
            issues.append(f"{plane_id}: invalid horizon {plane.get('horizon')!r}")
        if plane.get("status") not in VALID_STATUSES:
            issues.append(f"{plane_id}: invalid status {plane.get('status')!r}")

        adapters = set(_string_list(plane.get("adapters")))
        if not adapters or not adapters <= VALID_ADAPTERS:
            issues.append(f"{plane_id}: invalid adapters {sorted(adapters)!r}")
        if plane_id in NATIVE_ONLY_PLANES and adapters != {"native"}:
            issues.append(f"{plane_id}: plane is native-only")

        if str(plane.get("source", "")).strip() == "":
            issues.append(f"{plane_id}: source provenance is required")
        if not _string_list(plane.get("inputs")):
            issues.append(f"{plane_id}: at least one signed input is required")
        if not _string_list(plane.get("acceptance")):
            issues.append(f"{plane_id}: acceptance criteria are required")

    if ready:
        if document.get("status") != "active":
            issues.append("release_ready requires status 'active'")
        for plane in planes:
            if isinstance(plane, dict) and plane.get("status") != "validated":
                issues.append(
                    f"{plane.get('id', '<unnamed>')}: release_ready requires status 'validated'"
                )
    return issues, document


def summary(document: dict[str, Any]) -> dict[str, int]:
    result = {"total": 0, "v1.0.0": 0, "post-1.0": 0, "planned": 0}
    for plane in document.get("planes", []):
        if not isinstance(plane, dict):
            continue
        result["total"] += 1
        horizon = plane.get("horizon")
        if horizon in result:
            result[horizon] += 1
        if plane.get("status") == "planned":
            result["planned"] += 1
    return result
