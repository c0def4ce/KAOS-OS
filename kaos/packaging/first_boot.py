"""Planned native first-boot service inventory (ADR-0003).

The manifest declares the inputs of the stable `first-boot-services` plane. It
does not implement any unit: one-shot work remains marker-gated, no entry may
carry secret material, and release_ready stays false until an install path is
validated.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from kaos.packaging.stable_plan import StablePlanError, load as load_plan

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INVENTORY = ROOT / "docs" / "native" / "first-boot-services.json"
PLANE_ID = "first-boot-services"
VALID_ADAPTERS = frozenset({"native"})
VALID_KINDS = frozenset({"package", "unit"})
VALID_STATUSES = frozenset({"declared", "planned", "validated"})
FORBIDDEN_KEYS = frozenset(
    {"password", "passwd", "secret", "token", "api_key", "private_key"}
)
ID_RE = re.compile(r"^[a-z0-9][a-z0-9.+-]*$")


class FirstBootInventoryError(Exception):
    """The native first-boot inventory is missing or malformed."""


def inventory_path(path: Path | str | None = None) -> Path:
    return Path(
        path or os.environ.get("KAOS_FIRST_BOOT_INVENTORY", DEFAULT_INVENTORY)
    )


def load(path: Path | str | None = None) -> dict[str, Any]:
    source = inventory_path(path)
    if not source.is_file():
        raise FirstBootInventoryError(f"first-boot inventory not found: {source}")
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeError) as error:
        raise FirstBootInventoryError(f"{source}: invalid JSON: {error}") from error
    if not isinstance(data, dict):
        raise FirstBootInventoryError(f"{source}: top level must be an object")
    return data


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str) and item.strip()]


def validate(
    path: Path | str | None = None,
    plan_path: Path | str | None = None,
) -> tuple[list[str], dict[str, Any] | None]:
    """Return (issues, document). Any issue blocks the inventory from being trusted."""
    try:
        document = load(path)
    except FirstBootInventoryError as error:
        return [str(error)], None

    issues: list[str] = []
    if not str(document.get("version", "")):
        issues.append("first-boot inventory version is required")
    if document.get("policy") != "ADR-0003":
        issues.append(
            f"first-boot inventory policy must be ADR-0003, got {document.get('policy')!r}"
        )
    if document.get("status") not in ("planned", "active"):
        issues.append(f"invalid first-boot inventory status: {document.get('status')!r}")
    if set(document.get("adapters", [])) != VALID_ADAPTERS:
        issues.append("first-boot inventory is native-only")
    ready = document.get("release_ready")
    if not isinstance(ready, bool):
        issues.append("first-boot inventory release_ready must be a boolean")
    if not str(document.get("source", "")).strip():
        issues.append("first-boot inventory source provenance is required")
    marker = str(document.get("marker", ""))
    if not marker.startswith("/var/lib/kaos/"):
        issues.append("first-boot marker must live under /var/lib/kaos")
    if not _string_list(document.get("invariants")):
        issues.append("first-boot inventory invariants are required")

    entries = document.get("entries")
    if not isinstance(entries, list) or not entries:
        issues.append("first-boot inventory must contain entries")
        entries = []

    seen: set[str] = set()
    for index, entry in enumerate(entries):
        label = f"entries[{index}]"
        if not isinstance(entry, dict):
            issues.append(f"{label} must be an object")
            continue
        entry_id = str(entry.get("id", ""))
        if not ID_RE.fullmatch(entry_id):
            issues.append(f"{label}: invalid id {entry_id!r}")
        elif entry_id in seen:
            issues.append(f"duplicate first-boot input: {entry_id}")
        seen.add(entry_id)

        if entry.get("kind") not in VALID_KINDS:
            issues.append(f"{entry_id}: invalid kind {entry.get('kind')!r}")
        if entry.get("status") not in VALID_STATUSES:
            issues.append(f"{entry_id}: invalid status {entry.get('status')!r}")
        if not str(entry.get("purpose", "")).strip():
            issues.append(f"{entry_id}: purpose is required")
        if entry.get("secret_free") is not True:
            issues.append(f"{entry_id}: entry must be secret_free")
        forbidden = FORBIDDEN_KEYS.intersection(entry)
        if forbidden:
            issues.append(
                f"{entry_id}: forbidden secret fields {sorted(forbidden)!r}"
            )
        if entry.get("one_shot") not in (True, False):
            issues.append(f"{entry_id}: one_shot must be a boolean")
        if entry.get("marker_gated") not in (True, False):
            issues.append(f"{entry_id}: marker_gated must be a boolean")
        if (
            entry.get("kind") == "unit"
            and entry.get("one_shot") is True
            and entry.get("marker_gated") is not True
        ):
            issues.append(f"{entry_id}: one-shot units must be marker-gated")

    try:
        plan = load_plan(plan_path)
    except StablePlanError as error:
        issues.append(f"stable plan: {error}")
        plan = {}
    planes = plan.get("planes", []) if isinstance(plan, dict) else []
    target = next(
        (
            plane
            for plane in planes
            if isinstance(plane, dict) and plane.get("id") == PLANE_ID
        ),
        None,
    )
    if target is None:
        issues.append(f"stable plan missing {PLANE_ID} plane")
    else:
        expected = set(_string_list(target.get("inputs")))
        for item in sorted(expected - seen):
            issues.append(f"first-boot inventory missing input {item!r}")
        for item in sorted(seen - expected):
            issues.append(f"first-boot inventory has undeclared input {item!r}")

    if ready:
        if document.get("status") != "active":
            issues.append("release_ready requires status 'active'")
        for entry in entries:
            if isinstance(entry, dict) and entry.get("status") != "validated":
                issues.append(
                    f"{entry.get('id', '<unnamed>')}: release_ready requires status 'validated'"
                )

    return issues, document


def summary(document: dict[str, Any]) -> dict[str, int]:
    result = {"total": 0, "package": 0, "unit": 0, "planned": 0, "validated": 0}
    for entry in document.get("entries", []):
        if not isinstance(entry, dict):
            continue
        result["total"] += 1
        kind = str(entry.get("kind", ""))
        if kind in result:
            result[kind] += 1
        status = str(entry.get("status", ""))
        if status in result:
            result[status] += 1
    return result
