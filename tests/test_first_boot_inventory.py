"""Tests for the planned native first-boot service inventory."""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from kaos.packaging.first_boot import (
    DEFAULT_INVENTORY,
    FirstBootInventoryError,
    load,
    summary,
    validate,
)
from tools.ci.validate import check_first_boot_inventory


def shipped() -> dict:
    return json.loads(DEFAULT_INVENTORY.read_text(encoding="utf-8"))


def write_temp(directory: str, data: dict) -> Path:
    path = Path(directory) / "first-boot-services.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


class TestFirstBootInventory(unittest.TestCase):
    def test_shipped_inventory_passes(self):
        issues, document = validate()
        self.assertEqual(issues, [])
        self.assertIsNotNone(document)
        counts = summary(document)
        self.assertEqual(counts["total"], 8)
        self.assertEqual(counts["package"], 6)
        self.assertEqual(counts["unit"], 2)
        self.assertEqual(counts["planned"], 1)

    def test_ci_check_passes(self):
        self.assertEqual(check_first_boot_inventory().errors, [])

    def test_inventory_is_native_only(self):
        with tempfile.TemporaryDirectory() as directory:
            data = shipped()
            data["adapters"] = ["wsl", "native"]
            issues, _ = validate(write_temp(directory, data))
        self.assertTrue(any("native-only" in issue for issue in issues))

    def test_one_shot_units_must_be_marker_gated(self):
        with tempfile.TemporaryDirectory() as directory:
            data = shipped()
            entry = next(
                item
                for item in data["entries"]
                if item["id"] == "kaos-firstboot.service"
            )
            entry["marker_gated"] = False
            issues, _ = validate(write_temp(directory, data))
        self.assertTrue(any("one-shot units must be marker-gated" in issue for issue in issues))

    def test_entries_must_be_secret_free(self):
        with tempfile.TemporaryDirectory() as directory:
            data = shipped()
            data["entries"][0]["secret_free"] = False
            issues, _ = validate(write_temp(directory, data))
        self.assertTrue(any("entry must be secret_free" in issue for issue in issues))

    def test_baked_secret_field_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            data = shipped()
            data["entries"][0]["password"] = "baked"
            issues, _ = validate(write_temp(directory, data))
        self.assertTrue(any("forbidden secret fields" in issue for issue in issues))

    def test_stable_plan_coverage_is_exact(self):
        with tempfile.TemporaryDirectory() as directory:
            data = shipped()
            data["entries"] = [
                item for item in data["entries"] if item["id"] != "ufw"
            ]
            issues, _ = validate(write_temp(directory, data))
        self.assertTrue(any("missing input 'ufw'" in issue for issue in issues))

    def test_undeclared_input_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            data = shipped()
            data["entries"].append(
                {
                    "id": "extra.service",
                    "kind": "unit",
                    "status": "planned",
                    "one_shot": True,
                    "marker_gated": True,
                    "secret_free": True,
                    "purpose": "Not in the stable plan.",
                }
            )
            issues, _ = validate(write_temp(directory, data))
        self.assertTrue(any("undeclared input 'extra.service'" in issue for issue in issues))

    def test_release_ready_fails_while_units_are_planned(self):
        with tempfile.TemporaryDirectory() as directory:
            data = copy.deepcopy(shipped())
            data["status"] = "active"
            data["release_ready"] = True
            issues, _ = validate(write_temp(directory, data))
        self.assertTrue(any("release_ready requires status 'validated'" in issue for issue in issues))

    def test_load_uses_environment_override(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write_temp(directory, shipped())
            with mock.patch.dict(
                "os.environ", {"KAOS_FIRST_BOOT_INVENTORY": str(path)}
            ):
                self.assertEqual(load()["version"], "1.0.0")

    def test_missing_inventory_is_an_error(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(
                FirstBootInventoryError, "first-boot inventory not found"
            ):
                load(Path(directory) / "missing.json")


if __name__ == "__main__":
    unittest.main()
