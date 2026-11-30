"""Static guards for the KAOS first-boot unit, its script and the installed-root finalizer."""

from __future__ import annotations

import importlib.util
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "firstboot" / "kaos-firstboot.sh"
UNIT = ROOT / "tools" / "firstboot" / "kaos-firstboot.service"
FINALIZE = ROOT / "tools" / "build" / "finalize-installed-root.sh"
DRIVER = ROOT / "tools" / "build" / "drive-installed-firstboot.py"


def load_driver():
    spec = importlib.util.spec_from_file_location("drive_installed_firstboot", DRIVER)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class TestFirstBootScript(unittest.TestCase):
    def setUp(self) -> None:
        self.text = SCRIPT.read_text(encoding="utf-8")

    def test_script_is_guarded_by_the_marker(self) -> None:
        self.assertIn('MARKER=/var/lib/kaos/first-boot-complete', self.text)
        self.assertIn('[ -e "$MARKER" ]', self.text)

    def test_marker_is_written_last(self) -> None:
        marker_write = self.text.index(': > "$MARKER"')
        self.assertGreater(marker_write, self.text.index("useradd"))
        self.assertGreater(marker_write, self.text.index("ufw --force enable"))
        self.assertGreater(marker_write, self.text.index("20auto-upgrades"))

    def test_firewall_is_deny_in_allow_out_loopback_only(self) -> None:
        self.assertIn("ufw default deny incoming", self.text)
        self.assertIn("ufw default allow outgoing", self.text)
        self.assertIn("ufw allow in on lo", self.text)
        self.assertNotRegex(self.text, r"ufw allow (?!in on lo)")

    def test_passwords_are_never_on_a_command_line_or_echoed(self) -> None:
        self.assertIn("read -r -s", self.text)
        self.assertIn("chpasswd", self.text)
        self.assertNotRegex(self.text, r"echo\s+\"?\$(first|second|password)")
        self.assertNotRegex(self.text, r"useradd[^\n]*\$(first|second|password)")

    def test_no_secret_literals_or_passwordless_sudo(self) -> None:
        self.assertNotIn("NOPASSWD", self.text)
        self.assertNotIn("kaos:kaos", self.text)
        self.assertIsNone(
            re.search(r"(?i)\b(password|passwd|secret|token)=['\"]?(?![$(])[^\s'\"]{3,}", self.text)
        )


class TestFirstBootUnit(unittest.TestCase):
    def setUp(self) -> None:
        self.text = UNIT.read_text(encoding="utf-8")

    def test_unit_is_one_shot_and_marker_gated(self) -> None:
        self.assertIn("Type=oneshot", self.text)
        self.assertIn("ConditionPathExists=!/var/lib/kaos/first-boot-complete", self.text)

    def test_unit_runs_before_any_login_prompt(self) -> None:
        before = next(line for line in self.text.splitlines() if line.startswith("Before="))
        self.assertIn("getty@tty1.service", before)
        self.assertIn("serial-getty@ttyS0.service", before)

    def test_unit_uses_the_console(self) -> None:
        self.assertIn("TTYPath=/dev/console", self.text)
        self.assertIn("StandardInput=tty", self.text)


class TestFinalizer(unittest.TestCase):
    def setUp(self) -> None:
        self.text = FINALIZE.read_text(encoding="utf-8")

    def test_removes_every_live_only_piece(self) -> None:
        for piece in (
            "getty@tty1.service.d/autologin.conf",
            "serial-getty@ttyS0.service.d/autologin.conf",
            "kaos-live-report",
            "kaos-live-shell",
            "userdel -r kaos",
        ):
            with self.subTest(piece=piece):
                self.assertIn(piece, self.text)

    def test_locks_root_and_marks_machine_id_uninitialized(self) -> None:
        self.assertIn('usermod -p "!" root', self.text)
        self.assertIn("uninitialized", self.text)

    def test_refuses_passwordless_sudo_in_the_source_root(self) -> None:
        self.assertIn("NOPASSWD", self.text)
        self.assertIn("die", self.text)


class TestInstallDriver(unittest.TestCase):
    def test_markers_must_appear_in_order(self) -> None:
        driver = load_driver()
        transcript = "login: x KAOS_FIRSTBOOT=complete ... login:"
        self.assertEqual(
            driver.ordered_markers(transcript, ("KAOS_FIRSTBOOT=complete", "login:")),
            ["KAOS_FIRSTBOOT=complete", "login:"],
        )
        early_login = "login: x KAOS_FIRSTBOOT=complete"
        self.assertEqual(
            driver.ordered_markers(early_login, ("login:", "KAOS_FIRSTBOOT=complete")),
            ["login:", "KAOS_FIRSTBOOT=complete"],
        )
        self.assertEqual(
            driver.ordered_markers("KAOS_FIRSTBOOT=complete", ("KAOS_FIRSTBOOT=complete", "login:")),
            ["KAOS_FIRSTBOOT=complete"],
        )

    def test_prompts_cover_every_upstream_question(self) -> None:
        driver = load_driver()
        prompts = [prompt for prompt, _ in driver.PROMPTS]
        for expected in (
            "Please enter the new hostname",
            "Please enter the new root password",
            "Enter a user name:",
        ):
            self.assertTrue(any(expected in prompt for prompt in prompts), expected)

    def test_driver_never_prints_generated_passwords(self) -> None:
        text = DRIVER.read_text(encoding="utf-8")
        self.assertNotRegex(text, r"print\([^)]*password")
        self.assertIn("secrets.token_urlsafe", text)
        self.assertTrue(re.search(r"del password", text))


if __name__ == "__main__":
    unittest.main()
