"""Tests for external image checksum verification."""

from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from tools.ci.validate import check_externals
from tools.ci.verify_externals import expected_hashes, verify, write_manifest


class TestVerifyExternals(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.image = self.root / "image.wsl"
        self.image.write_bytes(b"kaos image")
        digest = hashlib.sha256(b"kaos image").hexdigest()
        (self.root / "SHA256SUMS").write_text(
            f"{digest} *image.wsl\n", encoding="utf-8"
        )
        self.digest = digest

    def test_expected_hashes_parser(self):
        self.assertEqual(expected_hashes(self.root / "SHA256SUMS"), {"image.wsl": self.digest})

    def test_verify_ok(self):
        report = verify(self.root, ("image.wsl",))
        self.assertTrue(report["ok"])
        self.assertEqual(report["files"]["image.wsl"]["sha256"], self.digest)

    def test_verify_mismatch(self):
        (self.root / "SHA256SUMS").write_text("0" * 64 + " *image.wsl\n", encoding="utf-8")
        report = verify(self.root, ("image.wsl",))
        self.assertFalse(report["ok"])

    def test_required_file_missing(self):
        report = verify(self.root, ("missing.wsl",))
        self.assertFalse(report["ok"])
        self.assertFalse(report["files"]["missing.wsl"]["present"])

    def test_write_manifest(self):
        path = write_manifest(self.root, verify(self.root, ("image.wsl",)))
        self.assertTrue(path.exists())
        self.assertIn("releases.ubuntu.com", path.read_text(encoding="utf-8"))

    def test_validator_integrates_externals(self):
        workspace = self.root / "workspace"
        (workspace / "externals").mkdir(parents=True)
        (workspace / "externals" / "SHA256SUMS").write_text(
            f"{self.digest} *image.wsl\n", encoding="utf-8"
        )
        (workspace / "externals" / "image.wsl").write_bytes(b"kaos image")
        self.assertEqual(check_externals(workspace).errors, [])

        (workspace / "externals" / "image.wsl").write_bytes(b"tampered")
        self.assertTrue(check_externals(workspace).errors)


if __name__ == "__main__":
    unittest.main()
