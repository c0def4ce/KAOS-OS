"""Tests for KAOS Core configuration persistence."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from kaos.core.config import KAOSConfig, config_path, load_config, save_config


class TestConfig(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "config.json"

    def test_defaults(self):
        with patch.dict(os.environ, {"KAOS_CONFIG": str(self.path)}):
            config = load_config()
            self.assertEqual(config.adapter, "auto")
            self.assertFalse(config.telemetry)
            self.assertEqual(config.api_url, "http://127.0.0.1:7610")

    def test_save_and_reload(self):
        with patch.dict(os.environ, {"KAOS_CONFIG": str(self.path)}):
            config = KAOSConfig(adapter="wsl", telemetry=True, model_dir="/models")
            saved = save_config(config)
            self.assertEqual(saved, self.path)
            loaded = load_config()
            self.assertEqual(loaded.adapter, "wsl")
            self.assertTrue(loaded.telemetry)
            self.assertEqual(loaded.model_dir, "/models")
            self.assertEqual(json.loads(self.path.read_text())["adapter"], "wsl")

    def test_config_path_uses_environment(self):
        with patch.dict(os.environ, {"KAOS_CONFIG": str(self.path)}):
            self.assertEqual(config_path(), self.path)


if __name__ == "__main__":
    unittest.main()
