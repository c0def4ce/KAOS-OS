"""Tests for the Phase 4 validation-matrix harness."""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from tools.ci.validation_matrix import (
    DEFAULT_MATRIX,
    blockers,
    load,
    summary,
    validate_document,
    validate_file,
)


def shipped() -> dict:
    return json.loads(DEFAULT_MATRIX.read_text(encoding="utf-8"))


class TestValidationMatrix(unittest.TestCase):
    def test_shipped_matrix_passes(self):
        document = load()
        self.assertEqual(validate_document(document), [])
        counts = summary(document)
        self.assertEqual(counts["total"], len(document["cases"]))
        self.assertGreater(counts["validated"], 0)
        self.assertTrue(blockers(document))

    def test_missing_dimension_is_rejected(self):
        document = shipped()
        document["cases"] = [
            case for case in document["cases"] if case["dimension"] != "Updates"
        ]
        issues = validate_document(document)
        self.assertTrue(any("no case for dimension 'Updates'" in item for item in issues))

    def test_validated_case_requires_evidence(self):
        document = shipped()
        document["cases"][0]["evidence"] = ""
        issues = validate_document(document)
        self.assertTrue(any("requires evidence" in item for item in issues))

    def test_duplicate_ids_are_rejected(self):
        document = shipped()
        document["cases"][1]["id"] = document["cases"][0]["id"]
        issues = validate_document(document)
        self.assertTrue(any("duplicate case id" in item for item in issues))

    def test_invalid_status_is_rejected(self):
        document = shipped()
        document["cases"][0]["status"] = "done"
        issues = validate_document(document)
        self.assertTrue(any("invalid status" in item for item in issues))

    def test_validate_file_reports_missing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            issues = validate_file(Path(directory) / "missing.json")
        self.assertTrue(any("not found" in item for item in issues))

    def test_deep_copy_does_not_mutate_shipped_document(self):
        document = copy.deepcopy(shipped())
        original = json.dumps(document, sort_keys=True)
        document["cases"].pop()
        self.assertNotEqual(json.dumps(document, sort_keys=True), original)
        self.assertEqual(validate_document(shipped()), [])


if __name__ == "__main__":
    unittest.main()
