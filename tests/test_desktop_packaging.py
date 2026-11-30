"""Tests for the offline native desktop package manifest."""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from kaos.desktop.packaging import (
    DEFAULT_PACKAGES,
    PackageManifestError,
    load,
    require_release_ready,
    validate,
)


LICENSES = DEFAULT_PACKAGES.with_name("licenses.json")


def shipped_data() -> dict:
    return json.loads(DEFAULT_PACKAGES.read_text(encoding="utf-8"))


class TestPackageManifest(unittest.TestCase):
    def test_shipped_manifest_passes(self):
        issues, manifest = validate()
        self.assertEqual(issues, [])
        self.assertIsNotNone(manifest)
        self.assertFalse(manifest.release_ready)
        self.assertEqual(len(manifest.packages), 6)

    def test_release_ready_requires_signed_packages(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "packages.json"
            data = shipped_data()
            data["release_ready"] = True
            path.write_text(json.dumps(data), encoding="utf-8")
            issues, _ = validate(path, LICENSES)
        self.assertTrue(any("status 'signed'" in issue for issue in issues))

    def test_unknown_component_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "packages.json"
            data = shipped_data()
            data["packages"][0]["component"] = "Missing Framework"
            path.write_text(json.dumps(data), encoding="utf-8")
            issues, _ = validate(path, LICENSES)
        self.assertTrue(any("Missing Framework" in issue for issue in issues))

    def test_unknown_app_id_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "packages.json"
            data = shipped_data()
            data["packages"][0]["app_id"] = "not-in-catalog"
            path.write_text(json.dumps(data), encoding="utf-8")
            issues, _ = validate(path, LICENSES)
        self.assertTrue(any("unknown app_id" in issue for issue in issues))

    def test_full_session_cannot_be_a_wsl_package(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "packages.json"
            data = shipped_data()
            entry = next(item for item in data["packages"] if item["name"] == "kaos-session")
            entry["adapters"] = ["wsl"]
            path.write_text(json.dumps(data), encoding="utf-8")
            issues, _ = validate(path, LICENSES)
        self.assertTrue(any("kaos-session" in issue for issue in issues))

    def test_upstream_plasma_package_cannot_be_a_wsl_package(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "packages.json"
            data = shipped_data()
            entry = next(
                item for item in data["packages"] if item["name"] == "kaos-plasma-session"
            )
            entry["adapters"] = ["wsl", "native"]
            path.write_text(json.dumps(data), encoding="utf-8")
            issues, _ = validate(path, LICENSES)
        self.assertTrue(any("ADR-0001/ADR-0009" in issue for issue in issues))

    def test_upstream_plasma_spdx_must_match_component(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "packages.json"
            data = shipped_data()
            entry = next(
                item for item in data["packages"] if item["name"] == "kaos-plasma-session"
            )
            entry["spdx"] = "MIT"
            path.write_text(json.dumps(data), encoding="utf-8")
            issues, _ = validate(path, LICENSES)
        self.assertTrue(any("upstream binary component" in issue for issue in issues))

    def test_require_release_ready_fails_closed(self):
        with self.assertRaisesRegex(PackageManifestError, "not release-ready"):
            require_release_ready("kaos-session")

    def test_signed_release_is_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "packages.json"
            data = copy.deepcopy(shipped_data())
            data["release_ready"] = True
            for package in data["packages"]:
                package["status"] = "signed"
            path.write_text(json.dumps(data), encoding="utf-8")
            (Path(directory) / "licenses.json").write_text(
                LICENSES.read_text(encoding="utf-8"), encoding="utf-8"
            )
            self.assertEqual(validate(path, LICENSES)[0], [])
            self.assertEqual(require_release_ready("kaos-session", path).name, "kaos-session")

    def test_invalid_status_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "packages.json"
            data = shipped_data()
            data["packages"][0]["status"] = "magic"
            path.write_text(json.dumps(data), encoding="utf-8")
            issues, manifest = validate(path, LICENSES)
        self.assertTrue(any("invalid status" in issue for issue in issues))
        self.assertIsNone(manifest)

    def test_load_uses_environment_override(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "packages.json"
            path.write_text(json.dumps(shipped_data()), encoding="utf-8")
            with patch.dict("os.environ", {"KAOS_DESKTOP_PACKAGES": str(path)}):
                self.assertEqual(len(load().packages), 6)


if __name__ == "__main__":
    unittest.main()
