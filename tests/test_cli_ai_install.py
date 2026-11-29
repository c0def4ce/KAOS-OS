"""Tests for signed-catalog model installation through the KAOS CLI."""

from __future__ import annotations

import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from kaos.core import cli
from kaos.core.config import KAOSConfig


class TestCliAiInstall(unittest.TestCase):
    def test_parser_accepts_signed_catalog_install(self):
        args = cli.build_parser().parse_args(
            [
                "ai",
                "install",
                "--catalog-id",
                "reviewed",
                "--catalog",
                "manifest.json",
                "--signature",
                "manifest.sig",
                "--keyring",
                "keyring.gpg",
            ]
        )
        self.assertEqual(args.catalog_id, "reviewed")
        self.assertEqual(args.catalog, "manifest.json")
        self.assertEqual(args.keyring, "keyring.gpg")

    def test_install_from_catalog_records_provenance(self):
        payload = b"fake gguf weights"
        checksum = hashlib.sha256(payload).hexdigest()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / "catalog.json"
            manifest.write_text(
                json.dumps(
                    {
                        "version": "1.0",
                        "models": [
                            {
                                "id": "reviewed",
                                "tier": "A",
                                "filename": "reviewed.gguf",
                                "sha256": checksum,
                                "licence": "Apache-2.0",
                                "source_url": "https://example.test/reviewed.gguf",
                                "quantization": "Q4_K_M",
                                "context_length": 8192,
                                "licence_review": True,
                                "size_bytes": len(payload),
                                "status": "signed",
                                "revision": "rev-1",
                                "reviewer": "legal@example.test",
                                "signed_at": "2026-11-29",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            def fake_download(url, destination, expected=None, timeout=30.0):
                target = Path(destination)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(payload)
                return target

            env = {"KAOS_MODEL_REGISTRY": str(root / "registry.json")}
            config = KAOSConfig(model_dir=str(root / "models"))
            args = cli.build_parser().parse_args(
                ["ai", "install", "--catalog-id", "reviewed", "--catalog", str(manifest)]
            )
            with (
                patch.dict(os.environ, env),
                patch.object(cli, "load_config", return_value=config),
                patch("kaos.ai.downloader.download_file", side_effect=fake_download),
                redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(cli.cmd_ai(args), 0)

            records = json.loads((root / "registry.json").read_text(encoding="utf-8"))
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["revision"], "rev-1")
            self.assertEqual(records[0]["reviewer"], "legal@example.test")
            self.assertTrue(records[0]["licence_review"])
            self.assertTrue(records[0]["installed"])


if __name__ == "__main__":
    unittest.main()
