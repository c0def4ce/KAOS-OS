"""Backing-inventory coverage for the stable v1.0.0 capability plan.

Four v1.0.0 planes declare signed upstream inputs in the common package
baseline. The first-boot plane declares units and packages in a dedicated
marker/secret-checked inventory. This gate requires every v1.0.0 plane to have
one of those backing inventories and rejects stale or unbacked plane entries.
It does not mark any plane validated; that still requires its own evidence.
"""

from __future__ import annotations

from pathlib import Path

from kaos.packaging.baseline import (
    BASELINE_COVERED_PLANS,
    DEFAULT_BASELINE,
    DEFAULT_STABLE_PLAN,
    validate_stable_plan_coverage,
)
from kaos.packaging.first_boot import (
    DEFAULT_INVENTORY,
    PLANE_ID as FIRST_BOOT_PLAN_ID,
    validate as validate_first_boot,
)
from kaos.packaging.stable_plan import StablePlanError, load as load_plan

INVENTORY_BACKED_PLANS = frozenset({FIRST_BOOT_PLAN_ID})
BACKED_V1_PLANS = frozenset(BASELINE_COVERED_PLANS) | INVENTORY_BACKED_PLANS


def validate(
    plan_path: Path | str | None = None,
    baseline_path: Path | str | None = None,
    inventory_path: Path | str | None = None,
) -> list[str]:
    """Return issues when a v1.0.0 plane has no trusted backing inventory."""
    plan_source = Path(plan_path or DEFAULT_STABLE_PLAN)
    try:
        document = load_plan(plan_source)
    except StablePlanError as error:
        return [str(error)]

    planes = document.get("planes", []) if isinstance(document, dict) else []
    v1_ids = {
        str(plane.get("id", ""))
        for plane in planes
        if isinstance(plane, dict)
        and plane.get("horizon") == "v1.0.0"
        and str(plane.get("id", ""))
    }

    issues: list[str] = []
    for plane_id in sorted(v1_ids - BACKED_V1_PLANS):
        issues.append(f"stable v1.0.0 plane {plane_id!r} has no backing inventory")
    for plane_id in sorted(BACKED_V1_PLANS - v1_ids):
        issues.append(
            f"backing inventory references non-v1.0.0 plane {plane_id!r}"
        )

    issues.extend(
        validate_stable_plan_coverage(baseline_path, plan_path)
    )
    first_boot_issues, _ = validate_first_boot(inventory_path, plan_path)
    issues.extend(first_boot_issues)
    return issues
