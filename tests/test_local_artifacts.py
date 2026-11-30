"""Tests for local-only artifact isolation."""

from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

from tools.ci.local_artifacts import ROOT, inspect_document, load


class TestLocalArtifacts(unittest.TestCase):
    def test_shipped_record_marks_everything_local_only(self) -> None:
        issues, _ = inspect_document(load(), ROOT, require_present=False)
        self.assertEqual(issues, [])

    def test_local_only_flag_is_required(self) -> None:
        document = load()
        document["artifacts"][0]["local_only"] = False
        issues, _ = inspect_document(document, ROOT, require_present=False)
        self.assertTrue(any("local_only" in issue for issue in issues))

    def test_recorded_artifacts_are_untracked_and_ignored(self) -> None:
        if not (ROOT / ".git").exists():
            self.skipTest("clean export has no git metadata")
        paths = [str(artifact.get("path", "")) for artifact in load()["artifacts"]]
        self.assertTrue(paths)
        tracked = subprocess.run(
            ["git", "ls-files", "--", *paths],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(tracked.returncode, 0)
        self.assertEqual(tracked.stdout.splitlines(), [])
        for path in paths:
            with self.subTest(path=path):
                ignored = subprocess.run(
                    ["git", "check-ignore", "-q", "--", path],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(ignored.returncode, 0)

    def test_dist_tree_is_ignored_and_untracked(self) -> None:
        ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("dist/", ignored)
        if not (ROOT / ".git").exists():
            self.skipTest("clean export has no git metadata")
        tracked = subprocess.run(
            ["git", "ls-files", "dist/"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(tracked.returncode, 0)
        self.assertEqual(tracked.stdout.splitlines(), [])


if __name__ == "__main__":
    unittest.main()
