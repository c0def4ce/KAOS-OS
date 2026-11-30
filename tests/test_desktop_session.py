"""Tests for the adapter-aware desktop session contract."""

from __future__ import annotations

import unittest
from unittest.mock import patch

from kaos.desktop.session import (
    AppCatalog,
    DesktopApp,
    SessionError,
    launch,
    launch_plan,
)


class TestAppCatalog(unittest.TestCase):
    def setUp(self):
        self.catalog = AppCatalog()

    def test_apps(self):
        self.assertIsNotNone(self.catalog.get("kaos-ai-chat"))
        self.assertEqual(len(self.catalog.list()), 6)

    def test_wslg_app_plan(self):
        app = self.catalog.get("kaos-settings")
        command, notes = launch_plan(app, "wsl")
        self.assertEqual(command, ["kaos-settings"])
        self.assertIn("WSLg", notes)
        self.assertIn("no KAOS shell session", notes)

    def test_full_session_blocked_on_wsl(self):
        app = self.catalog.get("kaos-session")
        with self.assertRaises(SessionError):
            launch_plan(app, "wsl")

    def test_full_session_allowed_on_native_plan(self):
        app = self.catalog.get("kaos-session")
        self.assertTrue(app.full_session)
        command, notes = launch_plan(app, "native")
        self.assertEqual(command, ["kaos-session"])
        self.assertIn("ADR-0007/ADR-0009", notes)

    def test_plasma_session_is_native_only_and_planned(self):
        app = self.catalog.get("kaos-plasma-session")
        self.assertIsNotNone(app)
        self.assertTrue(app.full_session)
        with self.assertRaises(SessionError):
            launch_plan(app, "wsl")
        command, notes = launch_plan(app, "native")
        self.assertEqual(command, ["startplasma-x11"])
        self.assertIn("ADR-0007/ADR-0009", notes)

    def test_unknown_adapter(self):
        app = self.catalog.get("kaos-settings")
        with self.assertRaises(SessionError):
            launch_plan(app, "other")

    def test_no_launch_without_explicit_execute(self):
        app = self.catalog.get("kaos-settings")
        with patch("kaos.desktop.session.shutil.which", return_value="/usr/bin/kaos-settings"):
            with patch("kaos.desktop.session.subprocess.Popen") as popen:
                launch(app, "wsl")
                popen.assert_not_called()
                launch(app, "wsl", execute=True)
                popen.assert_called_once_with(["kaos-settings"])

    def test_execute_rejects_missing_executable(self):
        app = self.catalog.get("kaos-settings")
        with patch("kaos.desktop.session.shutil.which", return_value=None):
            with patch("kaos.desktop.session.subprocess.Popen") as popen:
                with self.assertRaisesRegex(SessionError, "executable not found"):
                    launch(app, "wsl", execute=True)
                popen.assert_not_called()

    def test_command_must_be_non_empty_argv(self):
        app = DesktopApp("bad", "Bad", (), True)
        with self.assertRaisesRegex(SessionError, "non-empty argv"):
            launch_plan(app, "wsl")

    def test_native_session_execute_waits_for_signed_package(self):
        app = self.catalog.get("kaos-session")
        with patch("kaos.desktop.session.shutil.which", return_value="/usr/bin/kaos-session"):
            with patch("kaos.desktop.session.subprocess.Popen") as popen:
                with self.assertRaisesRegex(SessionError, "not release-ready"):
                    launch(app, "native", execute=True)
                popen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
