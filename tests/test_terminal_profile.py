"""Tests for KAOS Windows Terminal profile cleanup."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from kaos.connect import terminal_profile
from kaos.core import lifecycle


class TestTerminalProfile(unittest.TestCase):
    def test_strip_comments_preserves_string_literals(self):
        source = (
            '{\n'
            '  // KAOS comment\n'
            '  "url": "https://example.test/a,}",\n'
            '  "names": ["a", "b",],\n'
            '  /* block */ "flag": true,\n'
            '}'
        )
        cleaned = terminal_profile.strip_comments(source)
        data = json.loads(cleaned)
        self.assertEqual(data["url"], "https://example.test/a,}")
        self.assertEqual(data["names"], ["a", "b"])
        self.assertTrue(data["flag"])

    def test_add_and_remove_are_idempotent_and_scoped(self):
        data = {
            "profiles": {"list": [{"name": "Ubuntu", "guid": "{other}"}]},
            "schemes": [{"name": "Campbell"}],
        }
        first = terminal_profile.add_profile(data)
        second = terminal_profile.add_profile(data)
        self.assertTrue(first["profile_added"])
        self.assertFalse(second["profile_added"])
        self.assertEqual(len(terminal_profile.profile_list(data)), 2)

        removed = terminal_profile.remove_profile(data)
        again = terminal_profile.remove_profile(data)
        self.assertEqual(removed, {"profiles_removed": 1, "schemes_removed": 1})
        self.assertEqual(again, {"profiles_removed": 0, "schemes_removed": 0})
        self.assertEqual(terminal_profile.profile_list(data), [{"name": "Ubuntu", "guid": "{other}"}])
        self.assertEqual(data["schemes"], [{"name": "Campbell"}])

    def test_probe_reports_profile_from_commented_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = Path(directory) / "settings.json"
            settings.write_text(
                '{\n'
                '  // user comment\n'
                '  "profiles": {"list": [{"name": "KAOS", "colorScheme": "KAOS"}]},\n'
                '  "schemes": [{"name": "KAOS"}]\n'
                '}\n',
                encoding="utf-8",
            )
            report = terminal_profile.probe(settings)
            self.assertTrue(report["exists"])
            self.assertTrue(report["profile_present"])
            self.assertTrue(report["scheme_present"])

    def test_main_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            settings = Path(directory) / "settings.json"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(terminal_profile.main(["--settings", str(settings), "add"]), 0)
                self.assertTrue(terminal_profile.probe(settings)["profile_present"])
                self.assertEqual(terminal_profile.main(["--settings", str(settings), "remove"]), 0)
            self.assertFalse(terminal_profile.probe(settings)["profile_present"])


class TestLifecycleTerminalIntegration(unittest.TestCase):
    def test_uninstall_plan_includes_terminal_cleanup(self):
        from tests.test_lifecycle import manifest

        loaded = manifest()
        object.__setattr__(loaded, "terminal_settings", "/tmp/settings.json")
        plan = lifecycle.plan_uninstall(loaded)
        self.assertEqual(plan["steps"][-1][1:4], ["-m", "kaos.connect.terminal_profile", "--settings"])
        self.assertEqual(plan["steps"][-1][-1], "remove")


if __name__ == "__main__":
    unittest.main()
