"""Guard that planning notes stay outside the shipped repository."""

from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / ".future_features"


class TestFutureFeatureNotes(unittest.TestCase):
    def test_notes_directory_is_ignored(self) -> None:
        ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn(".future_features/", ignored)

    def test_no_planning_notes_are_tracked(self) -> None:
        if not (ROOT / ".git").exists():
            self.skipTest("clean export has no git metadata")
        tracked = subprocess.run(
            ["git", "ls-files", "--", ".future_features"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(tracked.returncode, 0)
        self.assertEqual(tracked.stdout.splitlines(), [])

    def test_local_notes_are_still_present(self) -> None:
        if not NOTES.is_dir():
            self.skipTest("clean export has no local planning notes")
        self.assertTrue(any(NOTES.glob("*.txt")))


if __name__ == "__main__":
    unittest.main()
