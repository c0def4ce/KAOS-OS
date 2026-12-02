"""Static guards for the Calamares installer configuration."""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock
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
        self.installer = (CONFIG / "kaos-installer").read_text(encoding="utf-8")
        self.media_resolver_path = CONFIG / "find-live-squashfs.py"
        self.media_resolver = self.media_resolver_path.read_text(encoding="utf-8")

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

    def test_root_check_precedes_unpackfs(self) -> None:
        self.assertLess(
            self.settings.index("      - mount"),
            self.settings.index("      - kaos-root-check"),
        )
        self.assertLess(
            self.settings.index("      - kaos-root-check"),
            self.settings.index("      - unpackfs"),
        )
        module_dir = CONFIG / "modules" / "kaos-root-check"
        module_desc = (module_dir / "module.desc").read_text(encoding="utf-8")
        self.assertFalse(module_desc.startswith("---\n---\n"))
        self.assertIn('name:       "kaos-root-check"', module_desc)
        self.assertIn('interface:  "python"', module_desc)
        module = (module_dir / "main.py").read_text(encoding="utf-8")
        self.assertIn("findmnt", module)
        self.assertIn('source.startswith("/dev/")', module)
        self.assertIn("minimumFreeBytes", module)

    def test_layout_check_runs_after_partitioning_before_mounting(self) -> None:
        self.assertLess(
            self.settings.index("      - partition"),
            self.settings.index("      - kaos-layout-check"),
        )
        self.assertLess(
            self.settings.index("      - kaos-layout-check"),
            self.settings.index("      - mount"),
        )
        module_dir = CONFIG / "modules" / "kaos-layout-check"
        module_desc = (module_dir / "module.desc").read_text(encoding="utf-8")
        self.assertIn('name:       "kaos-layout-check"', module_desc)
        self.assertIn('interface:  "python"', module_desc)

    def test_root_check_rejects_tmpfs_destination(self) -> None:
        module_path = CONFIG / "modules" / "kaos-root-check" / "main.py"
        stub = types.ModuleType("libcalamares")
        stub.globalstorage = types.SimpleNamespace(
            value=lambda key: "/tmp/calamares-root-test"
        )
        stub.job = types.SimpleNamespace(configuration={})
        with mock.patch.dict(sys.modules, {"libcalamares": stub}):
            spec = importlib.util.spec_from_file_location(
                "kaos_root_check_test", module_path
            )
            self.assertIsNotNone(spec)
            self.assertIsNotNone(spec.loader)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

        tmpfs = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout="tmpfs tmpfs /tmp\n",
            stderr="",
        )
        with mock.patch.object(module.subprocess, "run", return_value=tmpfs):
            result = module.run()
        self.assertIsNotNone(result)
        self.assertIn("not mounted on disk", result[0])

    def test_unpackfs_sources_live_squashfs(self) -> None:
        self.assertIn("source: /run/kaos-installer/filesystem.squashfs", self.unpackfs)
        self.assertIn("sourcefs: squashfs", self.unpackfs)
        self.assertIn("destination: /", self.unpackfs)

    def test_installer_media_is_preflighted_before_calamares(self) -> None:
        self.assertIn("/usr/local/libexec/kaos-installer/find-live-squashfs.py", self.installer)
        self.assertIn("unsquashfs -s", self.installer)
        self.assertIn("No disk changes were made", self.installer)
        self.assertIn("ln -sfn -- \"$source_file\" /run/kaos-installer/filesystem.squashfs", self.installer)
        self.assertIn("/tmp/.X11-unix/X*", self.installer)
        self.assertIn("/run/sddm/xauth_*", self.installer)
        self.assertIn('[[ -n "${DISPLAY:-}" ]] && command -v kdialog', self.installer)
        self.assertLess(self.installer.index("unsquashfs -s"), self.installer.index("exec /usr/bin/calamares"))

    def test_live_squashfs_resolver_checks_known_mounts_and_iso_mounts(self) -> None:
        self.assertIn("/run/live/medium", self.media_resolver)
        self.assertIn("/lib/live/mount/medium", self.media_resolver)
        self.assertIn("/cdrom", self.media_resolver)
        self.assertIn('"/usr/bin/findmnt", "-rn", "-t", "iso9660,udf"', self.media_resolver)
        self.assertIn('"filesystem.squashfs"', self.media_resolver)

    def test_live_squashfs_resolver_finds_fallback_mount_and_rejects_missing_file(self) -> None:
        resolver = self.media_resolver_path
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            primary = root / "primary"
            fallback = root / "fallback"
            source = fallback / "live" / "filesystem.squashfs"
            source.parent.mkdir(parents=True)
            source.write_bytes(b"test squashfs placeholder")

            resolved = subprocess.run(
                [sys.executable, str(resolver), str(primary), str(fallback)],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertEqual(resolved.stdout.strip(), str(source))

            missing = subprocess.run(
                [sys.executable, str(resolver), str(primary)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(missing.returncode, 1)

    def test_live_squashfs_resolver_mounts_unmounted_iso_read_only(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location("find_live_squashfs", self.media_resolver_path)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        resolver = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(resolver)

        with tempfile.TemporaryDirectory() as temporary_directory:
            mount_root = Path(temporary_directory)
            source = mount_root / "media-0" / "live" / "filesystem.squashfs"

            def run(
                command: list[str],
                **_kwargs: object,
            ) -> subprocess.CompletedProcess[str]:
                if command[0] == "/usr/bin/lsblk":
                    return subprocess.CompletedProcess(command, 0, "/dev/sr0 iso9660\n", "")
                if command[0] == "/usr/bin/mount":
                    source.parent.mkdir(parents=True)
                    source.write_bytes(b"test squashfs placeholder")
                    return subprocess.CompletedProcess(command, 0, "", "")
                self.fail(f"unexpected command: {command}")

            resolved = resolver.mount_unmounted_media(mount_root, run)

            self.assertEqual(resolved, source)
            self.assertEqual(source.read_bytes(), b"test squashfs placeholder")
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
        self.assertIn("efiBootMgr: /usr/bin/efibootmgr", self.bootloader)
        self.assertIn("grubInstall: /usr/sbin/grub-install", self.bootloader)
        self.assertIn("grubMkconfig: /usr/sbin/grub-mkconfig", self.bootloader)
        self.assertIn("grubProbe: /usr/sbin/grub-probe", self.bootloader)
        self.assertIn("grubCfg: /boot/grub/grub.cfg", self.bootloader)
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
        self.assertIn("Exec=pkexec /usr/local/sbin/kaos-installer", self.launcher)
        self.assertIn("TryExec=/usr/local/sbin/kaos-installer", self.launcher)
        self.assertIn("Terminal=false", self.launcher)
        self.assertNotIn("Autostart", self.launcher)

    def test_no_secrets_in_config(self) -> None:
        for name in ("password=", "token=", "secret=", "api_key="):
            with self.subTest(name=name):
                for path in CONFIG.rglob("*"):
                    if path.is_file() and path.suffix != ".pyc":
                        self.assertNotIn(name, path.read_text(encoding="utf-8"))


class TestCalamaresBuildScripts(unittest.TestCase):
    def test_prepare_script_exists_and_is_valid(self) -> None:
        script = ROOT / "tools" / "build" / "prepare-calamares-root.sh"
        self.assertTrue(script.is_file())
        text = script.read_text(encoding="utf-8")
        self.assertIn("calamares", text)
        self.assertIn("calamares-settings-ubuntu-common", text)
        self.assertIn("squashfs-tools", text)
        self.assertIn("pkexec", text)
        self.assertIn("libxcb-cursor0", text)
        self.assertIn("grub-pc-bin", text)
        self.assertIn("efibootmgr", text)
        self.assertNotIn(" grub-pc ", text)
        self.assertIn("QT_QPA_PLATFORM=offscreen", text)
        self.assertIn("settings.conf", text)
        self.assertIn("branding.desc", text)
        self.assertIn("squid.png", text)
        self.assertIn("languages.png", text)
        self.assertIn("kaos-installer.desktop", text)
        self.assertIn("find-live-squashfs.py", text)
        self.assertIn("kaos-layout-check/main.py", text)
        self.assertNotIn("calamares-repo-dir", text)

    def test_verify_script_exists_and_checks_no_autologin(self) -> None:
        script = ROOT / "tools" / "build" / "verify-calamares-install.sh"
        self.assertTrue(script.is_file())
        text = script.read_text(encoding="utf-8")
        self.assertIn("CALAMARES_INSTALL_VERIFIED", text)
        self.assertIn("no live autologin", text.lower().replace("-", " "))
        self.assertIn("sfdisk", text)
        self.assertIn('TABLE="${4:-gpt}"', text)
        self.assertIn('sudo chroot "$MOUNT" grub-install --target=i386-pc "$LOOP" 2>&1 | tee', text)
        self.assertNotIn('grub-install --target=i386-pc "$LOOP" 2>&1 || true', text)

    def test_plasma_root_includes_optiplex_hardware_support(self) -> None:
        script = ROOT / "tools" / "build" / "prepare-plasma-root.sh"
        text = script.read_text(encoding="utf-8")
        self.assertIn(
            "/etc/NetworkManager/conf.d/10-globally-managed-devices.conf",
            text,
        )
        self.assertIn("Ubuntu's vendor drop-in marks Ethernet unmanaged", text)
        for package in (
            "linux-firmware",
            "wpasupplicant",
            "iw",
            "rfkill",
            "ethtool",
            "pipewire-audio",
            "alsa-ucm-conf",
            "alsa-utils",
            "plasma-pa",
            "libgl1-mesa-dri",
            "i965-va-driver",
            "mesa-utils",
            "pciutils",
        ):
            with self.subTest(package=package):
                self.assertIn(package, text)

        verifier = (ROOT / "tools" / "build" / "verify-plasma-iso.sh").read_text(
            encoding="utf-8"
        )
        self.assertIn("KAOS_HARDWARE_SUPPORT_PACKAGES_READY=1", verifier)
        self.assertIn("KAOS_REALTEK_SUPPORT_READY=1", verifier)
        self.assertIn("r8169", text)
        self.assertIn("rtw88_usb", text)
        self.assertIn("rtl8xxxu", text)
        self.assertIn("KAOS_REQUIRE_INSTALLER_PREFLIGHT=1", verifier)
        self.assertIn("KAOS_INSTALLER_X11_LAUNCH=1", verifier)
        self.assertIn("pixels = blob[offset:]", verifier)
        self.assertNotIn("blob[offset:offset + 400000]", verifier)

        capture = text.split("cat > /usr/local/bin/kaos-plasma-capture <<'EOF'", 1)[1]
        self.assertIn("KAOS_INSTALLER_MEDIA_PREFLIGHT=1", capture)
        self.assertIn("KAOS_INSTALLER_MEDIA_ERROR=source-not-found", capture)
        self.assertIn("KAOS_LIVE_MOUNTS_BEGIN", capture)
        self.assertIn("findmnt -rn -o TARGET,SOURCE,FSTYPE", capture)
        self.assertIn("KAOS_LIVE_DEVICES_BEGIN", capture)
        self.assertIn("lsblk -nrpo NAME,FSTYPE,LABEL,MOUNTPOINTS", capture)
        self.assertIn("pkexec /usr/local/sbin/kaos-installer", capture)
        self.assertIn("env -u DISPLAY -u XAUTHORITY", capture)


class TestCalamaresLayoutCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        stub = types.ModuleType("libcalamares")
        stub.globalstorage = types.SimpleNamespace(value=lambda _key: None)
        with mock.patch.dict(sys.modules, {"libcalamares": stub}):
            module_path = CONFIG / "modules" / "kaos-layout-check" / "main.py"
            spec = importlib.util.spec_from_file_location(
                "kaos_layout_check_test", module_path
            )
            if spec is None or spec.loader is None:
                raise AssertionError("could not load KAOS layout-check module")
            cls.module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(cls.module)

    def _check_layout(
        self,
        firmware: str,
        table: str,
        partition_types: dict[str, str],
        root_device: str,
        esp_device: str | None = None,
        boot_target: str | None = None,
        esp_filesystem: str = "fat32",
    ) -> None:
        devices = {
            "/dev/sda": {
                "TYPE": "disk",
                "MAJ:MIN": "8:0",
                "PTTYPE": table,
            }
        }
        for index, (device, partition_type) in enumerate(
            partition_types.items(), start=1
        ):
            devices[device] = {
                "TYPE": "part",
                "PKNAME": "sda",
                "MAJ:MIN": f"8:{index}",
                "PARTTYPE": partition_type,
            }
        if boot_target == "/dev/sdb":
            devices["/dev/sdb"] = {
                "TYPE": "disk",
                "MAJ:MIN": "8:16",
                "PTTYPE": table,
            }

        def fake_lsblk(command: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
            columns = command[command.index("--output") + 1]
            device = command[-1]
            if columns == "PATH,TYPE":
                rows = [f"/dev/sda disk"]
                rows.extend(
                    f"{path} part"
                    for path in partition_types
                )
                output = "\n".join(rows)
            else:
                output = devices.get(device, {}).get(columns, "")
            return subprocess.CompletedProcess(command, 0, output, "")

        partitions = [{"device": root_device, "mountPoint": "/", "fs": "ext4"}]
        if esp_device:
            partitions.append(
                {
                    "device": esp_device,
                    "mountPoint": "/boot/efi",
                    "fs": esp_filesystem,
                }
            )
        boot_loader = {"installPath": boot_target} if boot_target else None
        with mock.patch.object(
            self.module.subprocess, "run", side_effect=fake_lsblk
        ):
            self.module.validate_layout(
                firmware,
                partitions,
                "/boot/efi" if firmware == "efi" else None,
                boot_loader,
            )

    def test_all_standard_firmware_and_partition_table_combinations(self) -> None:
        combinations = (
            (
                "bios",
                "dos",
                {"/dev/sda1": "0x83"},
                "/dev/sda1",
                None,
                "/dev/sda",
            ),
            (
                "bios",
                "gpt",
                {"/dev/sda1": self.module.BIOS_BOOT_GUID, "/dev/sda2": "0x8300"},
                "/dev/sda2",
                None,
                "/dev/sda",
            ),
            (
                "efi",
                "gpt",
                {"/dev/sda1": self.module.EFI_SYSTEM_GUID, "/dev/sda2": "0x8300"},
                "/dev/sda2",
                "/dev/sda1",
                None,
            ),
            (
                "efi",
                "dos",
                {"/dev/sda1": "0xef", "/dev/sda2": "0x83"},
                "/dev/sda2",
                "/dev/sda1",
                None,
            ),
        )
        for firmware, table, types, root, esp, target in combinations:
            with self.subTest(firmware=firmware, table=table):
                self._check_layout(firmware, table, types, root, esp, target)

    def test_bios_gpt_without_bios_boot_partition_is_rejected(self) -> None:
        with self.assertRaisesRegex(self.module.LayoutError, "BIOS Boot Partition"):
            self._check_layout(
                "bios", "gpt", {"/dev/sda2": "0x8300"}, "/dev/sda2",
                boot_target="/dev/sda",
            )

    def test_bios_requires_a_whole_disk_boot_target(self) -> None:
        with self.assertRaisesRegex(self.module.LayoutError, "no BIOS bootloader target"):
            self._check_layout(
                "bios", "dos", {"/dev/sda1": "0x83"}, "/dev/sda1"
            )

    def test_uefi_requires_an_esp_mountpoint(self) -> None:
        with self.assertRaisesRegex(self.module.LayoutError, "Assign exactly one"):
            self._check_layout(
                "efi",
                "dos",
                {"/dev/sda1": "0xef", "/dev/sda2": "0x83"},
                "/dev/sda2",
            )

    def test_uefi_requires_a_fat_filesystem(self) -> None:
        with self.assertRaisesRegex(self.module.LayoutError, "FAT filesystem"):
            self._check_layout(
                "efi",
                "dos",
                {"/dev/sda1": "0xef", "/dev/sda2": "0x83"},
                "/dev/sda2",
                "/dev/sda1",
                esp_filesystem="ext4",
            )

    def test_uefi_requires_esp_partition_type(self) -> None:
        with self.assertRaisesRegex(self.module.LayoutError, "not marked as an EFI"):
            self._check_layout(
                "efi",
                "gpt",
                {"/dev/sda1": "0x8300", "/dev/sda2": "0x8300"},
                "/dev/sda2",
                "/dev/sda1",
            )

    def test_uefi_requires_esp_on_the_root_disk(self) -> None:
        with self.assertRaisesRegex(self.module.LayoutError, "different disks"):
            with mock.patch.object(
                self.module,
                "_partition_details",
                return_value={
                    "id": "8:16",
                    "partition_type": self.module.EFI_SYSTEM_GUID,
                },
            ):
                self._check_layout(
                    "efi",
                    "gpt",
                    {"/dev/sda1": self.module.EFI_SYSTEM_GUID, "/dev/sda2": "0x8300"},
                    "/dev/sda2",
                    "/dev/sda1",
                )

    def test_bios_target_must_be_the_whole_root_disk(self) -> None:
        with self.assertRaisesRegex(self.module.LayoutError, "not the disk containing"):
            self._check_layout(
                "bios", "dos", {"/dev/sda1": "0x83"}, "/dev/sda1",
                boot_target="/dev/sdb",
            )


if __name__ == "__main__":
    unittest.main()
