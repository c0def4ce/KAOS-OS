"""SPDX release gate for the native desktop shell and Plasma groundwork.

ADR-0007 still governs first-party KAOS shell source. ADR-0009 adds a separate
channel for unmodified upstream Plasma/KWin/SDDM binaries installed from the
signed Ubuntu archive in native images only.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

DEFAULT_LICENSES = (
    Path(__file__).resolve().parents[2] / "docs" / "desktop" / "licenses.json"
)
UPSTREAM_BINARY_POLICY = "ADR-0009"


def expression_parts(expression: str) -> list[str]:
    return [
        part.strip().upper()
        for part in re.split(r"\s+(?:OR|AND)\s+|\(|\)", expression or "")
        if part.strip()
    ]


def compatible(expression: str) -> bool:
    """True when an SPDX expression permits the ADR-0007 posture.

    Accepts LGPL-3.0, MIT or LGPL-2.1-or-later options. Rejects GPL/AGPL-only
    components and missing identifiers.
    """
    parts = expression_parts(expression)
    if not parts:
        return False
    if any(part.startswith(("GPL-", "AGPL-")) for part in parts):
        return False
    return any(
        part.startswith("LGPL-3.0")
        or part == "MIT"
        or part == "LGPL-2.1-OR-LATER"
        for part in parts
    )


def is_upstream_binary(component: dict[str, Any]) -> bool:
    """True for the native-only upstream binary channel created by ADR-0009."""
    if str(component.get("policy", "")) != UPSTREAM_BINARY_POLICY:
        return False
    if str(component.get("distribution", "")) != "upstream-binary":
        return False
    adapters = set(component.get("adapters", []))
    return adapters == {"native"} and bool(expression_parts(str(component.get("spdx", ""))))


def allowed(component: dict[str, Any]) -> bool:
    if is_upstream_binary(component):
        return True
    return compatible(str(component.get("spdx", "")))


def validate(path: Path | str | None = None) -> tuple[list[str], list[dict[str, Any]]]:
    """Return (issues, components). Any issue blocks the release."""
    manifest = Path(path or os.environ.get("KAOS_LICENSE_MANIFEST", DEFAULT_LICENSES))
    if not manifest.exists():
        return [f"licence manifest not found: {manifest}"], []
    data = json.loads(manifest.read_text(encoding="utf-8"))
    components = data.get("components", [])
    issues: list[str] = []
    seen: set[str] = set()
    for component in components:
        name = component.get("name", "<unnamed>")
        expression = component.get("spdx", "")
        if name in seen:
            issues.append(f"duplicate component: {name}")
        seen.add(name)
        if not expression:
            issues.append(f"{name}: missing SPDX identifier")
        elif not allowed(component):
            issues.append(
                f"{name}: SPDX expression not allowed by ADR-0007 or ADR-0009: {expression}"
            )
    if not components:
        issues.append("licence manifest has no components")
    return issues, components
