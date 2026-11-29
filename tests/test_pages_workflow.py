"""Tests for the GitHub Pages workflow checker."""

from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path

from tools.ci.pages_workflow import (
    load,
    validate_document,
    validate_workflow_set,
)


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

    def test_jekyll_source_must_be_web(self) -> None:
        document = copy.deepcopy(self.document)
        build_steps = document["jobs"]["build"]["steps"]
        jekyll = next(
            step
            for step in build_steps
            if step.get("uses") == "actions/jekyll-build-pages@v1"
        )
        jekyll["with"]["source"] = "./"
        issues = validate_document(document)
        self.assertTrue(any("source must be './web'" in issue for issue in issues))

    def test_single_deploy_workflow_is_required(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workflows = Path(tmp) / ".github" / "workflows"
            workflows.mkdir(parents=True)
            (workflows / "jekyll-gh-pages.yml").write_text(
                "jobs:\n  deploy:\n    uses: actions/deploy-pages@v5\n",
                encoding="utf-8",
            )
            self.assertEqual(validate_workflow_set(tmp), [])
            (workflows / "pages.yml").write_text(
                "jobs:\n  deploy:\n    uses: actions/deploy-pages@v5\n",
                encoding="utf-8",
            )
            issues = validate_workflow_set(tmp)
            self.assertTrue(any("exactly one Pages deployer" in issue for issue in issues))


if __name__ == "__main__":
    unittest.main()
