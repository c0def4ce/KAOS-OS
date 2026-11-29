"""Tests for the ADR-0005 managed shared-directory contract."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from kaos.connect.shared_dirs import SharedDirectoryManager


class TestSharedDirectories(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Path(self.temp.name) / "shared-dirs.json"
        self.manager = SharedDirectoryManager(self.store)

    def test_create_and_list(self):
        target = Path(self.temp.name) / "Shared"
        record = self.manager.create(target, owner="linux")
        self.assertEqual(record.owner, "linux")
        self.assertTrue(record.case_sensitive)
        self.assertTrue((target / ".kaos-shared.json").exists())
        self.assertEqual([entry.path for entry in self.manager.list()], [str(target)])

    def test_owner_must_be_declared(self):
        with self.assertRaises(ValueError):
            self.manager.create(Path(self.temp.name) / "Bad", owner="both")

    def test_write_lock_and_release(self):
        target = Path(self.temp.name) / "Locked"
        self.manager.create(target, owner="windows")
        self.assertTrue(self.manager.check_write(target))
        self.assertFalse(self.manager.check_write(target))
        self.assertTrue(self.manager.release(target))
        self.assertTrue(self.manager.check_write(target))

    def test_unknown_directory_blocks_write(self):
        unknown = Path(self.temp.name) / "Unknown"
        unknown.mkdir()
        self.assertFalse(self.manager.check_write(unknown))

    def test_actor_must_match_declared_owner(self):
        target = Path(self.temp.name) / "WindowsOwned"
        self.manager.create(target, owner="windows")
        self.assertFalse(self.manager.check_write(target, actor="linux"))
        self.assertTrue(self.manager.check_write(target, actor="windows"))
        self.assertFalse(self.manager.release(target, actor="linux"))
        self.assertTrue(self.manager.release(target, actor="windows"))


if __name__ == "__main__":
    unittest.main()
