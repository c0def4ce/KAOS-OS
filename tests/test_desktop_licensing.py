"""Tests for the ADR-0007 SPDX release gate."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from kaos.desktop.licensing import compatible, is_upstream_binary, validate


class TestCompatible(unittest.TestCase):
    def test_allowed_expressions(self):
        for expression in (
            "LGPL-3.0-only",
            "LGPL-3.0-or-later",
            "MIT",
            "LGPL-2.1-or-later",
            "LGPL-2.1-only OR LGPL-3.0-only OR LicenseRef-KDE-Accepted-LGPL",
            "LGPL-3.0-only OR LicenseRef-KDE-Accepted-LGPL",
        ):
            self.assertTrue(compatible(expression), expression)

    def test_rejected_expressions(self):
        for expression in ("", "GPL-2.0-or-later", "AGPL-3.0-or-later", "LGPL-2.1-only", "Proprietary"):
            self.assertFalse(compatible(expression), expression)


    def test_adr0009_upstream_binary_channel(self):
        entry = {
            "name": "KWin",
            "spdx": "GPL-2.0-or-later",
            "policy": "ADR-0009",
            "distribution": "upstream-binary",
            "adapters": ["native"],
        }
        self.assertTrue(is_upstream_binary(entry))

    def test_adr0009_rejects_wsl_and_missing_adapters(self):
        base = {
            "name": "KWin",
            "spdx": "GPL-2.0-or-later",
            "policy": "ADR-0009",
            "distribution": "upstream-binary",
        }
        self.assertFalse(is_upstream_binary({**base, "adapters": ["wsl"]}))
        self.assertFalse(is_upstream_binary(base))


class TestManifest(unittest.TestCase):
    def test_shipped_manifest_passes(self):
        issues, components = validate()
        self.assertEqual(issues, [])
        self.assertTrue(components)

    def test_shipped_manifest_has_native_upstream_plasma_entries(self):
        issues, components = validate()
        self.assertEqual(issues, [])
        plasma = {item["name"]: item for item in components}
        for name in ("KDE Plasma", "KWin", "SDDM"):
            self.assertTrue(is_upstream_binary(plasma[name]), name)

    def test_bad_manifest_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "licenses.json"
            path.write_text(
                json.dumps(
                    {
                        "components": [
                            {"name": "Qt", "spdx": "GPL-3.0-only"},
                            {"name": "Unknown", "spdx": ""},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            issues, _ = validate(path)
            self.assertEqual(len(issues), 2)
            self.assertTrue(all("ADR-0007" in issue or "missing" in issue for issue in issues))


if __name__ == "__main__":
    unittest.main()
