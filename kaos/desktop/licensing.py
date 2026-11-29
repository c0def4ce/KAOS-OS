"""SPDX release gate for the native desktop shell (ADR-0007)."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

DEFAULT_LICENSES = (
    Path(__file__).resolve().parents[2] / "docs" / "desktop" / "licenses.json"
)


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
        elif not compatible(expression):
            issues.append(f"{name}: SPDX expression not allowed by ADR-0007: {expression}")
    if not components:
        issues.append("licence manifest has no components")
    return issues, components
