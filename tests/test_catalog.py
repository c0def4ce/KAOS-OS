"""Tests for the KAOS AI catalogue and signed-manifest gate."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from kaos.ai.catalog import (
    CatalogError,
    ModelCatalog,
    canonical_digest,
    sign_gpg_manifest,
    verify_gpg_manifest,
    verify_manifest,
)


class TestModelCatalog(unittest.TestCase):
    def test_tiers(self):
        catalog = ModelCatalog()
        self.assertEqual(
            sorted({entry.tier for entry in catalog.list()}), ["A", "B", "C"]
        )
        self.assertTrue(all(entry.tier == "C" for entry in catalog.list("C")))

    def test_placeholders_are_not_installable(self):
        catalog = ModelCatalog()
        for entry in catalog.list():
            ready, reason = catalog.installable(entry)
            self.assertFalse(ready)
            self.assertEqual(entry.status, "placeholder")
            self.assertTrue(reason)

    def test_to_record_requires_manifest(self):
        catalog = ModelCatalog()
        with self.assertRaises(CatalogError):
            catalog.to_record("kaos-assistant-4b")
        with self.assertRaises(CatalogError):
            catalog.to_record("missing")

    def test_custom_manifest_can_be_installable(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "catalog.json"
            path.write_text(
                json.dumps(
                    {
                        "version": "1",
                        "models": [
                            {
                                "id": "reviewed",
                                "tier": "A",
                                "filename": "reviewed.gguf",
                                "sha256": "a" * 64,
                                "licence": "Apache-2.0",
                                "source_url": "https://example.test/reviewed.gguf",
                                "quantization": "Q4_K_M",
                                "context_length": 8192,
                                "licence_review": True,
                                "size_bytes": 1000,
                                "status": "signed",
                                "revision": "rev-1",
                                "reviewer": "legal@example.test",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            catalog = ModelCatalog(path)
            entry = catalog.get("reviewed")
            self.assertIsNotNone(entry)
            self.assertTrue(catalog.installable(entry)[0])
            record = catalog.to_record("reviewed")
            self.assertTrue(record.licence_review)
            self.assertEqual(record.sha256, "a" * 64)


class TestManifestDigest(unittest.TestCase):
    def test_digest_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "manifest.json"
            signature = Path(directory) / "manifest.sha256"
            payload = {"models": [{"id": "a"}], "version": "1"}
            manifest.write_text(json.dumps(payload), encoding="utf-8")
            signature.write_text(canonical_digest(payload) + "  manifest.json\n", encoding="utf-8")
            valid, detail = verify_manifest(manifest, signature)
            self.assertTrue(valid)
            self.assertIn("manifest digest OK", detail)

            signature.write_text("0" * 64, encoding="utf-8")
            valid, detail = verify_manifest(manifest, signature)
            self.assertFalse(valid)
            self.assertIn("digest mismatch", detail)


@unittest.skipUnless(shutil.which("gpg"), "gpg is not available")
class TestGpgManifest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name) / "gnupg"
        self.home.mkdir(mode=0o700)
        self.env = patch.dict(os.environ, {"GNUPGHOME": str(self.home)})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.key = "KAOS Model Test <model-test@kaos.invalid>"
        subprocess.run(
            [
                "gpg",
                "--batch",
                "--pinentry-mode",
                "loopback",
                "--passphrase",
                "",
                "--quick-generate-key",
                self.key,
                "ed25519",
                "sign",
                "never",
            ],
            capture_output=True,
            check=True,
        )

    def test_sign_verify_and_tamper(self):
        manifest = Path(self.temp.name) / "manifest.json"
        signature = Path(self.temp.name) / "manifest.sig"
        keyring = Path(self.temp.name) / "keyring.gpg"
        manifest.write_text('{"version": "1", "models": []}', encoding="utf-8")

        signed, detail = sign_gpg_manifest(manifest, signature, self.key)
        self.assertTrue(signed, detail)
        verified, detail = verify_gpg_manifest(manifest, signature)
        self.assertTrue(verified, detail)

        with keyring.open("wb") as exported:
            subprocess.run(
                ["gpg", "--batch", "--yes", "--export", self.key],
                stdout=exported,
                check=True,
            )
        verified, detail = verify_gpg_manifest(manifest, signature, keyring)
        self.assertTrue(verified, detail)

        manifest.write_text('{"version": "1", "models": [{"id": "tampered"}]}', encoding="utf-8")
        verified, detail = verify_gpg_manifest(manifest, signature, keyring)
        self.assertFalse(verified)

    def test_catalog_gate_requires_valid_signature(self):
        manifest = Path(self.temp.name) / "signed-catalog.json"
        signature = Path(self.temp.name) / "signed-catalog.sig"
        keyring = Path(self.temp.name) / "catalog-keyring.gpg"
        payload = {
            "version": "1",
            "models": [
                {
                    "id": "reviewed",
                    "tier": "A",
                    "filename": "reviewed.gguf",
                    "sha256": "a" * 64,
                    "licence": "Apache-2.0",
                    "source_url": "https://example.test/reviewed.gguf",
                    "quantization": "Q4_K_M",
                    "context_length": 8192,
                    "licence_review": True,
                    "size_bytes": 1000,
                    "revision": "rev-1",
                    "reviewer": "legal@example.test",
                }
            ],
        }
        manifest.write_text(json.dumps(payload), encoding="utf-8")
        signed, detail = sign_gpg_manifest(manifest, signature, self.key)
        self.assertTrue(signed, detail)
        with keyring.open("wb") as exported:
            subprocess.run(
                ["gpg", "--batch", "--yes", "--export", self.key],
                stdout=exported,
                check=True,
            )

        env = {
            "KAOS_MODEL_CATALOG": str(manifest),
            "KAOS_MODEL_MANIFEST_SIG": str(signature),
            "KAOS_MODEL_MANIFEST_KEYRING": str(keyring),
        }
        with patch.dict(os.environ, env):
            catalog = ModelCatalog()
            entry = catalog.get("reviewed")
            self.assertIsNotNone(entry)
            self.assertTrue(catalog.installable(entry)[0])
            self.assertIn("GPG manifest signature OK", catalog.signature_detail)

        payload["models"][0]["sha256"] = "b" * 64
        manifest.write_text(json.dumps(payload), encoding="utf-8")
        with patch.dict(os.environ, env), self.assertRaises(CatalogError):
            ModelCatalog()


if __name__ == "__main__":
    unittest.main()
