"""Static guards for the Calamares installer configuration."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "tools" / "build" / "config" / "calamares"


class TestCalamaresSettings(unittest.TestCase):
    def setUp(self) -> None:
        self.settings = (CONFIG / "settings.conf").read_text(encoding="utf-8")
        self.branding = (CONFIG / "branding.desc").read_text(encoding="utf-8")
        self.partition = (CONFIG / "modules" / "partition.conf").read_text(encoding="utf-8")
        self.users = (CONFIG / "modules" / "users.conf").read_text(encoding="utf-8")
        self.bootloader = (CONFIG / "modules" / "bootloader.conf").read_text(encoding="utf-8")
        self.packages = (CONFIG / "modules" / "packages.conf").read_text(encoding="utf-8")

    def test_settings_defines_debian_ubuntu_pipeline(self) -> None:
        self.assertIn("welcome", self.settings)
        self.assertIn("locale", self.settings)
        self.assertIn("keyboard", self.settings)
        self.assertIn("partition", self.settings)
        self.assertIn("users", self.settings)
        self.assertIn("summary", self.settings)
        self.assertIn("unpackfs", self.settings)
        self.assertIn("initcpio", self.settings)
        self.assertIn("bootloader", self.settings)
        self.assertIn("disable-autologin: true", self.settings)

    def test_branding_uses_kaos_identity(self) -> None:
        self.assertIn("componentName: kaos", self.branding)
        self.assertIn("displayName: KAOS", self.branding)
        self.assertIn("shortName: KAOS", self.branding)
        self.assertIn("background: \"#010101\"", self.branding)

    def test_partition_configures_gpt_esp_and_ext4(self) -> None:
        self.assertIn('defaultPartitionTable: "gpt"', self.partition)
        self.assertIn('fs: "ext4"', self.partition)
        self.assertIn('fs: "fat32"', self.partition)
        self.assertIn("efiBootLoader: \"grub\"", self.partition)
        self.assertIn("removeAutologin: true", self.partition)
        self.assertIn("kaos-firstboot.service", self.partition)

    def test_users_config_requires_password_and_disables_autologin(self) -> None:
        self.assertIn("autologinUser: false", self.users)
        self.assertIn("doAutologin: false", self.users)
        self.assertIn("minLength: 8", self.users)
        self.assertIn("rootPasswordOptional: true", self.users)

    def test_bootloader_uses_signed_grub_and_secure_boot(self) -> None:
        self.assertIn("efiBootLoader: \"grub\"", self.bootloader)
        self.assertIn("secureBoot: true", self.bootloader)
        self.assertIn("installMBR: true", self.bootloader)
        self.assertIn("console=tty0", self.bootloader)

    def test_packages_install_kaos_and_remove_live(self) -> None:
        self.assertIn("kaos-session", self.packages)
        self.assertIn("kaos-settings", self.packages)
        self.assertIn("kaos-terminal", self.packages)
        self.assertIn("kaos-files", self.packages)
        self.assertIn("kaos-ai-chat", self.packages)
        self.assertIn("live-boot", self.packages)
        self.assertIn("casper", self.packages)
        self.assertIn("kaos-firstboot.service", self.packages)

    def test_no_secrets_in_config(self) -> None:
        for name in ("password=", "token=", "secret=", "api_key="):
            with self.subTest(name=name):
                for path in CONFIG.rglob("*"):
                    if path.is_file():
                        self.assertNotIn(name, path.read_text(encoding="utf-8"))


class TestCalamaresBuildScripts(unittest.TestCase):
    def test_prepare_script_exists_and_is_valid(self) -> None:
        script = ROOT / "tools" / "build" / "prepare-calamares-root.sh"
        self.assertTrue(script.is_file())
        text = script.read_text(encoding="utf-8")
        self.assertIn("calamares", text)
        self.assertIn("calamares-settings-ubuntu-common", text)
        self.assertIn("settings.conf", text)
        self.assertIn("branding.desc", text)

    def test_verify_script_exists_and_checks_no_autologin(self) -> None:
        script = ROOT / "tools" / "build" / "verify-calamares-install.sh"
        self.assertTrue(script.is_file())
        text = script.read_text(encoding="utf-8")
        self.assertIn("CALAMARES_INSTALL_VERIFIED", text)
        self.assertIn("no live autologin", text.lower().replace("-", " "))


if __name__ == "__main__":
    unittest.main()
