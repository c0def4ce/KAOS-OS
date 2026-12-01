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
        self.unpackfs = (CONFIG / "modules" / "unpackfs.conf").read_text(encoding="utf-8")
        self.launcher = (CONFIG / "kaos-installer.desktop").read_text(encoding="utf-8")

    def test_settings_defines_debian_ubuntu_pipeline(self) -> None:
        self.assertIn("modules-search: [ local,", self.settings)
        self.assertIn("sequence:\n  - show:\n      - welcome", self.settings)
        self.assertIn("  - exec:\n      - partition", self.settings)
        self.assertIn("welcome", self.settings)
        self.assertIn("locale", self.settings)
        self.assertIn("keyboard", self.settings)
        self.assertIn("partition", self.settings)
        self.assertIn("users", self.settings)
        self.assertIn("summary", self.settings)
        self.assertIn("unpackfs", self.settings)
        self.assertIn("initramfs", self.settings)
        self.assertIn("removeuser", self.settings)
        self.assertIn("displaymanager", self.settings)
        self.assertIn("services-systemd", self.settings)
        self.assertIn("bootloader", self.settings)
        self.assertIn("prompt-install: true", self.settings)
        self.assertIn("hide-back-and-next-during-exec: true", self.settings)
        self.assertNotIn("\nEOF", self.settings)

    def test_unpackfs_sources_live_squashfs(self) -> None:
        self.assertIn("source: /run/live/medium/live/filesystem.squashfs", self.unpackfs)
        self.assertIn("sourcefs: squashfs", self.unpackfs)
        self.assertIn("destination: /", self.unpackfs)

    def test_branding_uses_kaos_identity(self) -> None:
        self.assertIn("componentName: kaos", self.branding)
        self.assertIn("productName: KAOS", self.branding)
        self.assertIn("shortProductName: KAOS", self.branding)
        self.assertIn("SidebarBackgroundCurrent: \"#010101\"", self.branding)
        self.assertIn("slideshow: []", self.branding)

    def test_partition_uses_firmware_appropriate_layout(self) -> None:
        self.assertIn("defaultFileSystemType: ext4", self.partition)
        self.assertIn("allowManualPartitioning: true", self.partition)
        self.assertNotIn("defaultPartitionTable:", self.partition)
        self.assertNotIn("defaultPartitionLayout:", self.partition)

    def test_users_config_requires_password_and_disables_autologin(self) -> None:
        self.assertIn("doAutologin: false", self.users)
        self.assertIn("setRootPassword: false", self.users)
        self.assertIn("requireStrongPasswords: true", self.users)
        self.assertIn("action: etc", self.users)

    def test_bootloader_uses_supported_signed_shim_configuration(self) -> None:
        self.assertIn("efiBootLoader: sb-shim", self.bootloader)
        self.assertIn("efiBootloaderId: KAOS", self.bootloader)
        self.assertIn("installEFIFallback: true", self.bootloader)
        self.assertIn("console=tty0", self.bootloader)
        self.assertNotIn("secureBoot:", self.bootloader)

    def test_packages_install_kaos_and_remove_live(self) -> None:
        self.assertIn("kaos-session", self.packages)
        self.assertIn("kaos-settings", self.packages)
        self.assertIn("kaos-terminal", self.packages)
        self.assertIn("kaos-files", self.packages)
        self.assertIn("kaos-ai-chat", self.packages)
        self.assertIn("ufw", self.packages)
        self.assertIn("unattended-upgrades", self.packages)
        self.assertIn("live-boot", self.packages)
        self.assertIn("casper", self.packages)
        self.assertNotIn("enableServices", self.packages)

    def test_live_account_and_autologin_are_removed(self) -> None:
        removeuser = (CONFIG / "modules" / "removeuser.conf").read_text(encoding="utf-8")
        displaymanager = (CONFIG / "modules" / "displaymanager.conf").read_text(encoding="utf-8")
        services = (CONFIG / "modules" / "services-systemd.conf").read_text(encoding="utf-8")
        self.assertIn("username: kaos", removeuser)
        self.assertIn("configuration_file: /etc/sddm.conf.d/kaos-live.conf", displaymanager)
        self.assertIn("name: NetworkManager.service", services)
        self.assertIn("name: ufw.service", services)
        self.assertIn("name: unattended-upgrades.service", services)

    def test_installer_is_an_explicit_desktop_launch(self) -> None:
        self.assertIn("Name=Install KAOS", self.launcher)
        self.assertIn("Exec=pkexec calamares", self.launcher)
        self.assertIn("TryExec=calamares", self.launcher)
        self.assertIn("Terminal=false", self.launcher)
        self.assertNotIn("Autostart", self.launcher)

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
        self.assertIn("pkexec", text)
        self.assertIn("grub-pc-bin", text)
        self.assertNotIn(" grub-pc ", text)
        self.assertIn("QT_QPA_PLATFORM=offscreen", text)
        self.assertIn("settings.conf", text)
        self.assertIn("branding.desc", text)
        self.assertIn("squid.png", text)
        self.assertIn("languages.png", text)
        self.assertIn("kaos-installer.desktop", text)
        self.assertNotIn("calamares-repo-dir", text)

    def test_verify_script_exists_and_checks_no_autologin(self) -> None:
        script = ROOT / "tools" / "build" / "verify-calamares-install.sh"
        self.assertTrue(script.is_file())
        text = script.read_text(encoding="utf-8")
        self.assertIn("CALAMARES_INSTALL_VERIFIED", text)
        self.assertIn("no live autologin", text.lower().replace("-", " "))


if __name__ == "__main__":
    unittest.main()
