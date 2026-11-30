"""Tests for stable v1.0.0 backing-inventory coverage."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from kaos.packaging.plane_coverage import validate
from tools.ci.validate import check_plane_coverage


def shipped_plan() -> dict:
    source = Path(__file__).resolve().parents[1] / "docs" / "release" / "stable-v1-plan.json"
    return json.loads(source.read_text(encoding="utf-8"))


def write_plan(directory: str, data: dict) -> Path:
    path = Path(directory) / "stable-v1-plan.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


class TestPlaneCoverage(unittest.TestCase):
    def test_shipped_plan_covers_every_v1_plane(self):
        self.assertEqual(validate(), [])

    def test_ci_check_passes(self):
        self.assertEqual(check_plane_coverage().errors, [])

    def test_unbacked_v1_plane_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            data = shipped_plan()
            data["planes"].append(
                {
                    "id": "unbacked-plane",
                    "horizon": "v1.0.0",
                    "adapters": ["native"],
                    "status": "planned",
                    "source": "local test",
                    "inputs": ["example"],
                    "acceptance": ["example"],
                }
            )
            issues = validate(plan_path=write_plan(directory, data))
        self.assertTrue(
            any(
                "stable v1.0.0 plane 'unbacked-plane' has no backing inventory"
                in issue
                for issue in issues
            )
        )

    def test_stale_backing_reference_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            data = shipped_plan()
            data["planes"] = [
                plane
                for plane in data["planes"]
                if plane.get("id") != "plasma-desktop"
            ]
            issues = validate(plan_path=write_plan(directory, data))
        self.assertTrue(
            any(
                "backing inventory references non-v1.0.0 plane 'plasma-desktop'"
                in issue
                for issue in issues
            )
        )

    def test_missing_first_boot_inventory_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            issues = validate(
                inventory_path=Path(directory) / "missing-first-boot.json"
            )
        self.assertTrue(
            any("first-boot inventory not found" in issue for issue in issues)
        )

    def test_missing_stable_plan_is_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            issues = validate(plan_path=Path(directory) / "missing-plan.json")
        self.assertTrue(
            any("stable capability plan not found" in issue for issue in issues)
        )


if __name__ == "__main__":
    unittest.main()
