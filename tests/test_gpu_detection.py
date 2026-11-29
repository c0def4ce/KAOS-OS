"""Tests for shared GPU/ROCm detection across the pinned 10.2 layout."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from kaos import gpu

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "doctor"))
from kaos_doctor import detect_gpu  # noqa: E402


class TestRocmVersionDetection(unittest.TestCase):
    def test_environment_override_wins(self):
        def forbidden(_args):
            raise AssertionError("no probe should run when the version is pinned")

        with patch.dict(os.environ, {"KAOS_ROCM_VERSION": "10.2.1"}):
            self.assertEqual(gpu.detect_rocm_version(forbidden), "10.2.1")

    def test_reads_version_file(self):
        with tempfile.TemporaryDirectory() as temp:
            version_file = Path(temp) / "version"
            version_file.write_text("10.2.0\n", encoding="utf-8")
            with patch.object(gpu, "VERSION_FILES", (str(version_file),)):
                self.assertEqual(gpu.detect_rocm_version(lambda _args: ""), "10.2.0")

    def test_falls_back_to_package_metadata(self):
        def dpkg_probe(args):
            self.assertEqual(args[0], "dpkg-query")
            return "10.2.0-2\n10.1.0-1\n"

        with patch.object(gpu, "VERSION_FILES", ()):
            self.assertEqual(gpu.detect_rocm_version(dpkg_probe), "10.2.0")

    def test_prefers_highest_core_layout(self):
        with tempfile.TemporaryDirectory() as temp:
            older = Path(temp) / "old"
            newer = Path(temp) / "new"
            older.write_text("10.1.0\n", encoding="utf-8")
            newer.write_text("10.2.0\n", encoding="utf-8")
            with patch.object(gpu, "VERSION_FILES", (str(older), str(newer))):
                self.assertEqual(gpu.detect_rocm_version(lambda _args: ""), "10.2.0")

    def test_missing_metadata_returns_empty(self):
        with patch.object(gpu, "VERSION_FILES", ()):
            self.assertEqual(gpu.detect_rocm_version(lambda _args: ""), "")


class TestGpuArchDetection(unittest.TestCase):
    def test_reads_rocminfo(self):
        def probe(args):
            self.assertEqual(args, ["rocminfo"])
            return "Name: gfx1200\nMarketing Name: AMD Radeon RX 9060 XT\n"

        with patch.object(gpu.shutil, "which", return_value="/usr/bin/rocminfo"):
            self.assertEqual(gpu.detect_gpu_arch(probe), "gfx1200")

    def test_missing_rocminfo_returns_empty(self):
        with patch.object(gpu.shutil, "which", return_value=None):
            self.assertEqual(gpu.detect_gpu_arch(lambda _args: ""), "")


class TestDoctorIntegration(unittest.TestCase):
    def test_detect_gpu_uses_shared_detection(self):
        def probe(args):
            if args[0] == "rocminfo":
                return "Name: gfx1200\n"
            if args[0] == "dpkg-query":
                return "10.2.0-2\n"
            return ""

        with (
            patch.dict(os.environ, {"KAOS_ROCM_VERSION": "", "KAOS_GPU_ARCH": ""}),
            patch.object(gpu, "VERSION_FILES", ()),
            patch.object(gpu.shutil, "which", return_value="/usr/bin/rocminfo"),
            patch("kaos_doctor.run_cmd", side_effect=probe),
        ):
            facts = detect_gpu()
        self.assertEqual(facts["rocm_version"], "10.2.0")
        self.assertEqual(facts["gpu_arch"], "gfx1200")


if __name__ == "__main__":
    unittest.main()
