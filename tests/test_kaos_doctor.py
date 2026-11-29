"""Unit tests for kaos doctor's pure evaluation logic."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "doctor"))

from kaos_doctor import FAIL, PASS, SKIP, evaluate, version_at_least  # noqa: E402


def base_facts(**overrides):
    facts = {
        "api_available": True,
        "adapter": "wsl",
        "os_release": "26.04.1",
        "wsl_build": "2.4.4",
        "windows_build": "25H2",
        "rocm_version": "10.2.0",
        "adrenalin_version": "26.11.2",
        "gpu_arch": "gfx1200",
        "gpu_supported": True,
        "bundled_models": False,
        "licence_review": False,
    }
    facts.update(overrides)
    return facts


def statuses(checks):
    return {check.name: check.status for check in checks}


class TestVersionAtLeast(unittest.TestCase):
    def test_numeric_components(self):
        self.assertTrue(version_at_least("2.4.4", "2.4.4"))
        self.assertTrue(version_at_least("2.5.0", "2.4.4"))
        self.assertFalse(version_at_least("2.3.9", "2.4.4"))
        self.assertTrue(version_at_least("25H2", "25H2"))
        self.assertFalse(version_at_least("24H2", "25H2"))
        self.assertFalse(version_at_least("", "2.4.4"))


class TestEvaluate(unittest.TestCase):
    def test_pinned_stack_passes(self):
        result = statuses(evaluate(base_facts()))
        self.assertEqual(result["Base release"], PASS)
        self.assertEqual(result["WSL build"], PASS)
        self.assertEqual(result["Windows build"], PASS)
        self.assertEqual(result["ROCm"], PASS)
        self.assertEqual(result["Adrenalin"], PASS)
        self.assertEqual(result["GPU architecture"], PASS)
        self.assertEqual(result["GPU stack"], PASS)
        self.assertEqual(result["Model licence gate"], PASS)

    def test_old_wsl_fails(self):
        result = statuses(evaluate(base_facts(wsl_build="2.3.0")))
        self.assertEqual(result["WSL build"], FAIL)

    def test_old_base_release_fails(self):
        result = statuses(evaluate(base_facts(os_release="24.04.3")))
        self.assertEqual(result["Base release"], FAIL)

    def test_base_release_identifier_passes(self):
        # The official 26.04.1 WSL image reports VERSION_ID="26.04".
        result = statuses(evaluate(base_facts(os_release="26.04")))
        self.assertEqual(result["Base release"], PASS)

    def test_other_point_release_warns(self):
        result = statuses(evaluate(base_facts(os_release="26.04.2")))
        self.assertEqual(result["Base release"], "WARN")

    def test_native_adapter_skips_wsl_checks(self):
        result = statuses(evaluate(base_facts(adapter="native", adrenalin_version="")))
        self.assertEqual(result["WSL build / Windows build"], SKIP)
        self.assertEqual(result["Adrenalin"], SKIP)

    def test_unsupported_gpu_fails(self):
        result = statuses(evaluate(base_facts(gpu_supported=False)))
        self.assertEqual(result["GPU stack"], FAIL)

    def test_unreviewed_bundled_model_fails(self):
        result = statuses(evaluate(base_facts(bundled_models=True)))
        self.assertEqual(result["Model licence gate"], FAIL)

    def test_reviewed_bundled_model_passes(self):
        result = statuses(
            evaluate(base_facts(bundled_models=True, licence_review=True))
        )
        self.assertEqual(result["Model licence gate"], PASS)

    def test_missing_api_warns(self):
        result = statuses(evaluate(base_facts(api_available=False)))
        self.assertEqual(result["Platform API"], "WARN")


if __name__ == "__main__":
    unittest.main()
