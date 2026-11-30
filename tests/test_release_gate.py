"""Tests for the release-gate audit."""

from __future__ import annotations

import copy
import unittest

from tools.ci.release_gate import ROOT, load, validate_document


class TestReleaseGate(unittest.TestCase):
    def setUp(self) -> None:
        self.document = load()

    def test_shipped_checklist_is_ready_and_consistent(self) -> None:
        self.assertEqual(self.document["status"], "ready")
        self.assertTrue(self.document["release_ready"])
        self.assertEqual(validate_document(self.document, ROOT), [])

    def test_open_blocker_forbids_release_ready(self) -> None:
        document = copy.deepcopy(self.document)
        document["blockers"][1]["status"] = "open"
        issues = validate_document(document, ROOT)
        self.assertTrue(any("open blocker" in issue for issue in issues))

    def test_matrix_summary_must_match(self) -> None:
        document = copy.deepcopy(self.document)
        document["stability"]["validation_matrix"] = "39 cases, 39 validated, 0 partial, 0 planned"
        issues = validate_document(document, ROOT)
        self.assertTrue(any("does not match matrix.json" in issue for issue in issues))

    def test_checksum_tampering_is_rejected(self) -> None:
        document = copy.deepcopy(self.document)
        key = next(iter(document["artifact_checksums"]))
        document["artifact_checksums"][key] = "0" * 64
        issues = validate_document(document, ROOT)
        self.assertTrue(any(f"checksum {key}" in issue for issue in issues))

    def test_unsafe_evidence_path_is_rejected(self) -> None:
        document = copy.deepcopy(self.document)
        document["evidence"]["spec"] = "../../outside.txt"
        issues = validate_document(document, ROOT)
        self.assertTrue(any("unsafe path" in issue for issue in issues))


if __name__ == "__main__":
    unittest.main()
