"""Tests for the release-gate audit."""

from __future__ import annotations

import copy
import hashlib
import unittest
from unittest import mock

from tools.ci.release_gate import (
    ROOT,
    checksum_matches,
    load,
    validate_document,
)


class TestReleaseGate(unittest.TestCase):
    def setUp(self) -> None:
        self.document = load()

    def test_shipped_checklist_is_ready_and_consistent(self) -> None:
        self.assertEqual(self.document["status"], "ready")
        self.assertTrue(self.document["release_ready"])
        # CI checks a clean checkout that does not contain the local-only artifacts.
        self.assertEqual(
            validate_document(self.document, ROOT, require_local_artifacts=False), []
        )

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

    def test_checksum_accepts_line_ending_normalization(self) -> None:
        content = b"line one\nline two\n"
        crlf = content.replace(b"\n", b"\r\n")
        expected = hashlib.sha256(crlf).hexdigest()
        self.assertTrue(checksum_matches(content, expected))
        self.assertTrue(checksum_matches(crlf, expected))
        self.assertFalse(checksum_matches(content + b"tampered", expected))

    def test_ci_can_skip_absent_local_artifacts(self) -> None:
        missing = {
            "version": "1.0",
            "artifacts": [
                {
                    "path": "dist/does-not-exist.bin",
                    "sha256": "0" * 64,
                    "kind": "test",
                    "local_only": True,
                }
            ],
        }
        with mock.patch(
            "tools.ci.release_gate.load_local_artifacts", return_value=missing
        ):
            strict = validate_document(self.document, ROOT)
            relaxed = validate_document(
                self.document, ROOT, require_local_artifacts=False
            )
        self.assertTrue(any("required artifact is absent" in item for item in strict))
        self.assertFalse(any("required artifact is absent" in item for item in relaxed))

    def test_unsafe_evidence_path_is_rejected(self) -> None:
        document = copy.deepcopy(self.document)
        document["evidence"]["spec"] = "../../outside.txt"
        issues = validate_document(document, ROOT)
        self.assertTrue(any("unsafe path" in issue for issue in issues))

    def test_future_feature_notes_are_not_release_evidence(self) -> None:
        document = copy.deepcopy(self.document)
        document["evidence"]["spec"] = ".future_features/KAOS.txt"
        issues = validate_document(document, ROOT, require_local_artifacts=False)
        self.assertTrue(any("not release evidence" in issue for issue in issues))

    def test_uploaded_reports_are_not_release_evidence(self) -> None:
        document = copy.deepcopy(self.document)
        document["evidence"]["spec"] = (
            "issues/2026-11-30/kaos-log-2026-11-30T13-57-48-00-00-native.json"
        )
        issues = validate_document(document, ROOT, require_local_artifacts=False)
        self.assertTrue(
            any("uploaded diagnostic reports" in issue for issue in issues)
        )

    def test_future_note_checksum_is_rejected(self) -> None:
        document = copy.deepcopy(self.document)
        document["artifact_checksums"][".future_features/KAOS.txt"] = "0" * 64
        issues = validate_document(document, ROOT, require_local_artifacts=False)
        self.assertTrue(
            any("not release evidence" in issue for issue in issues)
        )

    def test_uploaded_report_checksum_is_rejected(self) -> None:
        document = copy.deepcopy(self.document)
        document["artifact_checksums"][
            "issues/2026-11-30/kaos-log-2026-11-30T13-57-48-00-00-native.json"
        ] = "0" * 64
        issues = validate_document(document, ROOT, require_local_artifacts=False)
        self.assertTrue(
            any("not release evidence" in issue for issue in issues)
        )

    def test_uploaded_test_results_are_not_release_evidence(self) -> None:
        document = copy.deepcopy(self.document)
        document["evidence"]["spec"] = "test-results/2026-11-30/kaos-test-run.json"
        issues = validate_document(document, ROOT, require_local_artifacts=False)
        self.assertTrue(any("test results" in issue for issue in issues))

    def test_local_artifact_is_not_release_evidence(self) -> None:
        document = copy.deepcopy(self.document)
        document["evidence"]["spec"] = "dist/test-release/SHA256SUMS"
        issues = validate_document(document, ROOT, require_local_artifacts=False)
        self.assertTrue(any("local-only" in issue for issue in issues))

    def test_local_artifact_checksum_is_rejected(self) -> None:
        document = copy.deepcopy(self.document)
        document["artifact_checksums"]["dist/test-release/SHA256SUMS"] = "0" * 64
        issues = validate_document(document, ROOT, require_local_artifacts=False)
        self.assertTrue(any("local-only" in issue for issue in issues))

    def test_diagnostic_log_report_check_is_recorded(self) -> None:
        check = next(
            (
                item
                for item in self.document["required_checks"]
                if item.get("id") == "diagnostic-log-report"
            ),
            None,
        )
        self.assertIsNotNone(check)
        self.assertEqual(check["status"], "validated")
        evidence = str(check["evidence"])
        self.assertIn("KAOS_GITHUB_TOKEN", evidence)
        self.assertNotIn("issues/", evidence)
        self.assertEqual(
            self.document["evidence"]["log_report_notes"], "docs/log/README.md"
        )

    def test_planning_notes_unbundled_check_is_recorded(self) -> None:
        check = next(
            (
                item
                for item in self.document["required_checks"]
                if item.get("id") == "planning-notes-unbundled"
            ),
            None,
        )
        self.assertIsNotNone(check)
        self.assertEqual(check["status"], "validated")
        evidence = str(check["evidence"])
        self.assertIn("gitignore", evidence)
        self.assertNotIn(" is authoritative", evidence)

    def test_checklist_never_calls_future_notes_authoritative(self) -> None:
        for check in self.document["required_checks"]:
            evidence = str(check.get("evidence", ""))
            with self.subTest(check=check.get("id")):
                if "KAOS.txt" in evidence:
                    self.assertNotIn(" is authoritative", evidence)


if __name__ == "__main__":
    unittest.main()
