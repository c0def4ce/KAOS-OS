"""Tests for the GitHub Pages workflow checker."""

from __future__ import annotations

import copy
import unittest

from tools.ci.pages_workflow import load, validate_document


class TestPagesWorkflow(unittest.TestCase):
    def setUp(self) -> None:
        self.document = load()

    def test_shipped_workflow_is_valid(self) -> None:
        self.assertEqual(validate_document(self.document), [])

    def test_main_branch_trigger_is_required(self) -> None:
        document = copy.deepcopy(self.document)
        document["on"]["push"]["branches"] = ["dev"]
        issues = validate_document(document)
        self.assertTrue(any("branches" in issue for issue in issues))

    def test_pages_write_permission_is_required(self) -> None:
        document = copy.deepcopy(self.document)
        document["permissions"]["pages"] = "read"
        issues = validate_document(document)
        self.assertTrue(any("permissions.pages" in issue for issue in issues))

    def test_upload_path_must_be_web(self) -> None:
        document = copy.deepcopy(self.document)
        build_steps = document["jobs"]["build"]["steps"]
        upload = next(
            step
            for step in build_steps
            if step.get("uses") == "actions/upload-pages-artifact@v3"
        )
        upload["with"]["path"] = "site"
        issues = validate_document(document)
        self.assertTrue(any("path must be 'web'" in issue for issue in issues))


if __name__ == "__main__":
    unittest.main()
