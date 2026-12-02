"""Tests for the shared signed package baseline (ADR-0003)."""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from kaos.packaging.baseline import (
    DEFAULT_BASELINE,
    DEFAULT_DESKTOP_PACKAGES,
    BaselineError,
    load,
    plan,
    validate,
    validate_stable_plan_coverage,
)
from tools.ci.validate import check_common_baseline


def shipped() -> dict:
    return json.loads(DEFAULT_BASELINE.read_text(encoding="utf-8"))


REPO_ROOT = DEFAULT_BASELINE.parents[2]


class TestCommonBaseline(unittest.TestCase):
    def test_shipped_manifest_passes(self):
        issues, manifest = validate()
        self.assertEqual(issues, [])
        self.assertIsNotNone(manifest)
        self.assertEqual(manifest.version, "1.0.0")
        self.assertEqual(len(manifest.packages), 68)

    def test_ci_check_passes(self):
        self.assertEqual(check_common_baseline().errors, [])

    def test_wsl_and_native_plans_keep_native_only_sessions_separate(self):
        wsl = plan("wsl")
        native = plan("native")
        self.assertEqual(len(wsl["upstream_packages"]), 31)
        self.assertEqual(len(native["upstream_packages"]), 63)
        self.assertNotIn("kaos-session", wsl["kaos_packages"])
        self.assertIn("kaos-session", native["kaos_packages"])
        for package in (
            "plasma-desktop",
            "plasma-workspace-wayland",
            "breeze-gtk-theme",
            "kde-config-gtk-style",
            "kwin-x11",
            "sddm",
            "falkon",
            "flameshot",
            "vokoscreen-ng",
        ):
            self.assertNotIn(package, wsl["upstream_packages"])
            self.assertIn(package, native["upstream_packages"])
        for package in ("cmake", "ninja-build", "podman", "kdevelop"):
            self.assertIn(package, wsl["upstream_packages"])
            self.assertIn(package, native["upstream_packages"])
        for package in ("calamares", "kpmcore", "grub", "polkit"):
            self.assertNotIn(package, wsl["upstream_packages"])
            self.assertIn(package, native["upstream_packages"])
        for package in (
            "ffmpeg",
            "gstreamer1.0-plugins-ugly",
            "wireplumber",
            "libva-utils",
        ):
            self.assertNotIn(package, wsl["upstream_packages"])
            self.assertIn(package, native["upstream_packages"])

    def test_falkon_is_installed_and_verified_in_the_plasma_image(self):
        plasma_builder = (REPO_ROOT / "tools" / "build" / "prepare-plasma-root.sh").read_text(
            encoding="utf-8"
        )
        self.assertIn("konsole falkon", plasma_builder)
        self.assertIn("/usr/bin/falkon", plasma_builder)
        self.assertIn("flameshot vokoscreen-ng", plasma_builder)
        self.assertIn("/usr/bin/flameshot", plasma_builder)
        self.assertIn("/usr/bin/vokoscreenNG", plasma_builder)
        self.assertIn("mkdir -p /usr/share/qt5", plasma_builder)

    def test_stable_plan_inputs_are_declared(self):
        self.assertEqual(validate_stable_plan_coverage(), [])

    def test_missing_installer_input_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "common-baseline.json"
            data = shipped()
            data["packages"] = [
                item for item in data["packages"] if item["name"] != "calamares"
            ]
            path.write_text(json.dumps(data), encoding="utf-8")
            issues = validate_stable_plan_coverage(path)
        self.assertTrue(
            any("installer-calamares: baseline missing input 'calamares'" in issue for issue in issues)
        )

    def test_missing_plasma_input_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "common-baseline.json"
            data = shipped()
            data["packages"] = [
                item
                for item in data["packages"]
                if item["name"] != "plasma-workspace-wayland"
            ]
            path.write_text(json.dumps(data), encoding="utf-8")
            issues = validate_stable_plan_coverage(path)
        self.assertTrue(
            any(
                "plasma-desktop: baseline missing input 'plasma-workspace-wayland'"
                in issue
                for issue in issues
            )
        )

    def test_missing_developer_toolchain_input_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "common-baseline.json"
            data = shipped()
            data["packages"] = [
                item for item in data["packages"] if item["name"] != "cmake"
            ]
            path.write_text(json.dumps(data), encoding="utf-8")
            issues = validate_stable_plan_coverage(path)
        self.assertTrue(
            any("developer-toolchains: baseline missing input 'cmake'" in issue for issue in issues)
        )

    def test_missing_media_codec_input_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "common-baseline.json"
            data = shipped()
            data["packages"] = [
                item for item in data["packages"] if item["name"] != "ffmpeg"
            ]
            path.write_text(json.dumps(data), encoding="utf-8")
            issues = validate_stable_plan_coverage(path)
        self.assertTrue(
            any("media-codecs: baseline missing input 'ffmpeg'" in issue for issue in issues)
        )

    def test_stable_plan_input_adapters_must_match_plane(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "common-baseline.json"
            data = shipped()
            entry = next(item for item in data["packages"] if item["name"] == "ffmpeg")
            entry["adapters"] = ["wsl", "native"]
            path.write_text(json.dumps(data), encoding="utf-8")
            issues = validate_stable_plan_coverage(path)
        self.assertTrue(
            any("media-codecs: input 'ffmpeg' adapters" in issue for issue in issues)
        )

    def test_adr0009_packages_are_native_only(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "common-baseline.json"
            data = shipped()
            entry = next(item for item in data["packages"] if item["name"] == "sddm")
            entry["adapters"] = ["wsl", "native"]
            path.write_text(json.dumps(data), encoding="utf-8")
            issues, _ = validate(path, DEFAULT_DESKTOP_PACKAGES)
        self.assertTrue(any("ADR-0009 packages are native-only" in issue for issue in issues))

    def test_adr0009_spdx_must_match_licence_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "common-baseline.json"
            data = shipped()
            entry = next(item for item in data["packages"] if item["name"] == "sddm")
            entry["spdx"] = "MIT"
            path.write_text(json.dumps(data), encoding="utf-8")
            issues, _ = validate(path, DEFAULT_DESKTOP_PACKAGES)
        self.assertTrue(any("SPDX differs from licence manifest" in issue for issue in issues))

    def test_adr0009_component_is_required(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "common-baseline.json"
            data = shipped()
            entry = next(item for item in data["packages"] if item["name"] == "kwin-x11")
            entry.pop("component", None)
            path.write_text(json.dumps(data), encoding="utf-8")
            issues, _ = validate(path, DEFAULT_DESKTOP_PACKAGES)
        self.assertTrue(any("component '' missing from licence manifest" in issue for issue in issues))

    def test_invalid_adapter_is_rejected(self):
        with self.assertRaisesRegex(BaselineError, "invalid adapter"):
            plan("android")

    def test_unknown_source_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "common-baseline.json"
            data = shipped()
            data["packages"][0]["source"] = "missing"
            path.write_text(json.dumps(data), encoding="utf-8")
            issues, _ = validate(path, DEFAULT_DESKTOP_PACKAGES)
        self.assertTrue(any("unknown source" in issue for issue in issues))

    def test_kaos_package_must_match_desktop_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "common-baseline.json"
            data = shipped()
            entry = next(item for item in data["packages"] if item["name"] == "kaos-files")
            entry["spdx"] = "MIT"
            path.write_text(json.dumps(data), encoding="utf-8")
            issues, _ = validate(path, DEFAULT_DESKTOP_PACKAGES)
        self.assertTrue(any("SPDX differs" in issue for issue in issues))

    def test_release_ready_fails_while_packages_are_planned(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "common-baseline.json"
            data = copy.deepcopy(shipped())
            data["status"] = "active"
            data["release_ready"] = True
            path.write_text(json.dumps(data), encoding="utf-8")
            issues, _ = validate(path, DEFAULT_DESKTOP_PACKAGES)
        self.assertTrue(any("release_ready requires status 'signed'" in issue for issue in issues))

    def test_upstream_package_status_is_constrained(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "common-baseline.json"
            data = shipped()
            data["packages"][0]["status"] = "planned"
            path.write_text(json.dumps(data), encoding="utf-8")
            issues, _ = validate(path, DEFAULT_DESKTOP_PACKAGES)
        self.assertTrue(any("upstream packages must be declared" in issue for issue in issues))

    def test_load_uses_environment_override(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "common-baseline.json"
            path.write_text(json.dumps(shipped()), encoding="utf-8")
            with mock.patch.dict(
                "os.environ", {"KAOS_COMMON_BASELINE": str(path)}
            ):
                self.assertEqual(load().version, "1.0.0")

    def test_both_image_builds_consume_the_manifest(self):
        root = DEFAULT_BASELINE.parents[2]
        wsl = (root / "tools" / "build" / "build-wsl.sh").read_text(encoding="utf-8")
        native = (root / "tools" / "build" / "prepare-live-root.sh").read_text(
            encoding="utf-8"
        )
        oobe = (root / "tools" / "build" / "config" / "kaos-oobe.sh").read_text(
            encoding="utf-8"
        )
        for source in (wsl, native):
            self.assertIn("tools/packaging/common_baseline.py", source)
            self.assertIn("--upstream-list", source)
            self.assertIn("--kaos-list", source)
        self.assertIn("common-baseline-upstream.txt", oobe)
        self.assertIn("apt-get install", oobe)


if __name__ == "__main__":
    unittest.main()
