"""Tests for the stable v1.0.0 capability plan."""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from kaos.packaging.stable_plan import DEFAULT_PLAN, load, summary, validate
from tools.ci.validate import check_stable_plan


def shipped() -> dict:
    return json.loads(DEFAULT_PLAN.read_text(encoding="utf-8"))


class TestStablePlan(unittest.TestCase):
    def test_shipped_plan_passes(self):
        issues, document = validate()
        self.assertEqual(issues, [])
        self.assertIsNotNone(document)
        self.assertFalse(document["release_ready"])
        self.assertEqual(summary(document), {
            "total": 9,
            "v1.0.0": 5,
            "post-1.0": 4,
            "planned": 9,
        })

    def test_ci_check_passes(self):
        self.assertEqual(check_stable_plan().errors, [])

    def test_duplicate_plane_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stable-v1-plan.json"
            data = shipped()
            data["planes"][1]["id"] = data["planes"][0]["id"]
            path.write_text(json.dumps(data), encoding="utf-8")
            issues, _ = validate(path)
        self.assertTrue(any("duplicate stable plane" in issue for issue in issues))

    def test_native_only_planes_reject_wsl(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stable-v1-plan.json"
            data = shipped()
            data["planes"][0]["adapters"] = ["wsl", "native"]
            path.write_text(json.dumps(data), encoding="utf-8")
            issues, _ = validate(path)
        self.assertTrue(any("native-only" in issue for issue in issues))

    def test_universal_installer_plane_is_native_only(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stable-v1-plan.json"
            data = shipped()
            plane = next(
                item
                for item in data["planes"]
                if item["id"] == "universal-installer-compatibility"
            )
            plane["adapters"] = ["wsl", "native"]
            path.write_text(json.dumps(data), encoding="utf-8")
            issues, _ = validate(path)
        self.assertTrue(any("native-only" in issue for issue in issues))

    def test_application_installer_plane_is_native_only(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stable-v1-plan.json"
            data = shipped()
            plane = next(
                item
                for item in data["planes"]
                if item["id"] == "application-installer-framework"
            )
            plane["adapters"] = ["wsl", "native"]
            path.write_text(json.dumps(data), encoding="utf-8")
            issues, _ = validate(path)
        self.assertTrue(any("native-only" in issue for issue in issues))

    def test_invalid_horizon_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stable-v1-plan.json"
            data = shipped()
            data["planes"][2]["horizon"] = "someday"
            path.write_text(json.dumps(data), encoding="utf-8")
            issues, _ = validate(path)
        self.assertTrue(any("invalid horizon" in issue for issue in issues))

    def test_release_ready_fails_while_planes_are_planned(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stable-v1-plan.json"
            data = copy.deepcopy(shipped())
            data["status"] = "active"
            data["release_ready"] = True
            path.write_text(json.dumps(data), encoding="utf-8")
            issues, _ = validate(path)
        self.assertTrue(any("release_ready requires status 'validated'" in issue for issue in issues))

    def test_source_notes_are_provenance_not_required_files(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "stable-v1-plan.json"
            data = shipped()
            data["planes"][0]["source"] = ".future_features/does-not-exist.txt"
            path.write_text(json.dumps(data), encoding="utf-8")
            issues, _ = validate(path)
            self.assertEqual(
                load(path)["planes"][0]["source"], ".future_features/does-not-exist.txt"
            )
        self.assertEqual(issues, [])


if __name__ == "__main__":
    unittest.main()
