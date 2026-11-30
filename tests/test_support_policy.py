"""Tests for the Phase 4 support and rollout policy gate."""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from tools.ci.support_policy import (
    DEFAULT_POLICY,
    load,
    validate_document,
    validate_file,
)


def shipped() -> dict:
    return json.loads(DEFAULT_POLICY.read_text(encoding="utf-8"))


class TestSupportPolicy(unittest.TestCase):
    def test_shipped_published_policy_passes(self):
        document = load()
        self.assertEqual(validate_document(document), [])
        self.assertEqual(document["status"], "published")
        self.assertTrue(document["release_ready"])
        self.assertFalse(document["esm_assumed"])
        self.assertTrue(document["rollback"]["validated"])
        self.assertTrue(document["uninstall"]["validated"])
        self.assertEqual(document["minimum_requirements"]["ram"], "32 GB")

    def test_release_ready_requires_validated_procedures(self):
        document = copy.deepcopy(shipped())
        document["status"] = "published"
        document["release_ready"] = True
        document["security_contact"] = "security@kaos.example"
        document["rollback"]["validated"] = False
        document["uninstall"]["validated"] = False
        issues = validate_document(document)
        self.assertTrue(any("validated rollback" in item for item in issues))
        self.assertTrue(any("validated uninstall" in item for item in issues))

        document["rollback"]["validated"] = True
        document["uninstall"]["validated"] = True
        self.assertEqual(validate_document(document), [])

    def test_esm_cannot_be_assumed(self):
        document = shipped()
        document["esm_assumed"] = True
        issues = validate_document(document)
        self.assertTrue(any("esm_assumed must be false" in item for item in issues))

    def test_telemetry_must_be_opt_in(self):
        document = shipped()
        document["telemetry"]["enabled_by_default"] = True
        issues = validate_document(document)
        self.assertTrue(any("telemetry must be disabled" in item for item in issues))

    def test_deadline_must_precede_support_end(self):
        document = shipped()
        document["esm_decision_deadline"] = "2032-01-31"
        issues = validate_document(document)
        self.assertTrue(any("must precede" in item for item in issues))

    def test_published_status_requires_release_ready(self):
        document = shipped()
        document["release_ready"] = False
        issues = validate_document(document)
        self.assertTrue(any("requires release_ready" in item for item in issues))

    def test_validate_file_reports_missing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            issues = validate_file(Path(directory) / "missing.json")
        self.assertTrue(any("not found" in item for item in issues))


if __name__ == "__main__":
    unittest.main()
