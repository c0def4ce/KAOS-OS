"""Tests for signed lifecycle plans and the `kaos update` CLI."""

from __future__ import annotations

import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from kaos.core import cli, lifecycle


def manifest_data(**overrides: object) -> dict:
    data = {
        "version": "1.0",
        "distro": "kaos-test",
        "packages": ["kaos-session", "kaos-settings"],
        "keyring": "/etc/apt/keyrings/kaos-desktop.gpg",
        "vhdx_dir": "/tmp/kaos-test.vhdx",
        "repositories": {"0.1.0": "/tmp/repo-010", "0.1.1": "/tmp/repo-011"},
        "images": {
            "0.1.0": {
                "path": "/tmp/kaos-v1.wsl",
                "sha256": "a" * 64,
                "checksums": "/tmp/SHA256SUMS",
                "signature": "/tmp/SHA256SUMS.asc",
            }
        },
        "data_paths": ["/tmp/kaos-data/marker.txt"],
    }
    data.update(overrides)
    return data


def manifest() -> lifecycle.LifecycleManifest:
    return lifecycle.LifecycleManifest.from_dict(manifest_data(), Path("update.json"))


class TestLifecycleManifest(unittest.TestCase):
    def test_valid_manifest_parses(self):
        loaded = manifest()
        self.assertEqual(loaded.distro, "kaos-test")
        self.assertEqual(loaded.packages, ("kaos-session", "kaos-settings"))
        self.assertEqual(loaded.repositories["0.1.0"], "/tmp/repo-010")

    def test_bad_version_is_rejected(self):
        with self.assertRaises(lifecycle.LifecycleError):
            lifecycle.LifecycleManifest.from_dict(manifest_data(version="2.0"), Path("u.json"))

    def test_bad_image_sha256_is_rejected(self):
        data = manifest_data()
        data["images"]["0.1.0"]["sha256"] = "xyz"
        with self.assertRaises(lifecycle.LifecycleError):
            lifecycle.LifecycleManifest.from_dict(data, Path("u.json"))

    def test_manifest_path_honours_environment(self):
        with patch.dict("os.environ", {"KAOS_UPDATE_MANIFEST": "/tmp/custom.json"}):
            self.assertEqual(lifecycle.manifest_path(), Path("/tmp/custom.json"))


class TestLifecycleVerification(unittest.TestCase):
    def test_verify_repository_uses_clearsigned_inrelease(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            in_release = root / "dists" / "resolute" / "InRelease"
            in_release.parent.mkdir(parents=True)
            in_release.write_text("signed metadata\n", encoding="utf-8")
            with patch.object(lifecycle, "_run", return_value="") as run:
                self.assertTrue(lifecycle.verify_repository(str(root), "/tmp/keyring.gpg"))
            argv = run.call_args.args[0]
            self.assertEqual(argv[-2], "--verify")
            self.assertEqual(argv[-1], str(in_release))
            self.assertIn("/tmp/keyring.gpg", argv)

    def test_verify_image_accepts_matching_signature_and_checksum(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image = root / "kaos.wsl"
            image.write_bytes(b"image payload")
            digest = hashlib.sha256(image.read_bytes()).hexdigest()
            checksums = root / "SHA256SUMS"
            checksums.write_text(f"{digest}  kaos.wsl\n", encoding="utf-8")
            signature = root / "SHA256SUMS.asc"
            signature.write_text("signature", encoding="utf-8")
            artifact = lifecycle.ImageArtifact(
                version="0.1.0",
                path=str(image),
                sha256=digest,
                checksums=str(checksums),
                signature=str(signature),
            )
            with patch.object(lifecycle, "_run", return_value=""):
                self.assertTrue(lifecycle.verify_image(artifact))

    def test_verify_image_rejects_checksum_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image = root / "kaos.wsl"
            image.write_bytes(b"image payload")
            checksums = root / "SHA256SUMS"
            checksums.write_text(f"{'a' * 64}  kaos.wsl\n", encoding="utf-8")
            signature = root / "SHA256SUMS.asc"
            signature.write_text("signature", encoding="utf-8")
            artifact = lifecycle.ImageArtifact(
                version="0.1.0",
                path=str(image),
                sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
                checksums=str(checksums),
                signature=str(signature),
            )
            with patch.object(lifecycle, "_run", return_value=""):
                with self.assertRaisesRegex(lifecycle.LifecycleError, "signed checksums"):
                    lifecycle.verify_image(artifact)


class TestLifecyclePlans(unittest.TestCase):
    def test_rollback_plan_pins_every_package(self):
        loaded = manifest()
        versions = {"kaos-session": "0.1.0", "kaos-settings": "0.1.0"}
        with (
            patch.object(lifecycle, "repository_versions", return_value=versions),
            patch.object(lifecycle, "verify_repository", return_value=True),
        ):
            plan = lifecycle.plan_rollback(loaded, "0.1.0")
        self.assertTrue(plan["dry_run"])
        self.assertEqual(
            plan["steps"][0],
            [
                "apt-get",
                "install",
                "--allow-downgrades",
                "-y",
                "kaos-session=0.1.0",
                "kaos-settings=0.1.0",
            ],
        )

    def test_rollback_rejects_incomplete_signed_repository(self):
        loaded = manifest()
        with patch.object(lifecycle, "repository_versions", return_value={"kaos-session": "0.1.0"}):
            with self.assertRaisesRegex(lifecycle.LifecycleError, "missing packages"):
                lifecycle.plan_rollback(loaded, "0.1.0")

    def test_image_rollback_adds_wsl_steps(self):
        loaded = manifest()
        versions = {"kaos-session": "0.1.0", "kaos-settings": "0.1.0"}
        with (
            patch.object(lifecycle, "repository_versions", return_value=versions),
            patch.object(lifecycle, "verify_repository", return_value=True),
            patch.object(lifecycle, "verify_image", return_value=True),
        ):
            plan = lifecycle.plan_rollback(loaded, "0.1.0", image=True)
        self.assertEqual(len(plan["steps"]), 3)
        self.assertEqual(plan["steps"][1], ["wsl.exe", "--unregister", "kaos-test"])
        self.assertEqual(plan["steps"][2][0:4], ["wsl.exe", "--import", "kaos-test", loaded.vhdx_dir])
        self.assertEqual(plan["verified"]["image"], "0.1.0")

    def test_uninstall_plan_and_data_retention(self):
        loaded = manifest()
        plan = lifecycle.plan_uninstall(loaded)
        self.assertEqual(plan["steps"][0], ["apt-get", "purge", "-y", "kaos-session", "kaos-settings"])
        with tempfile.TemporaryDirectory() as directory:
            marker = Path(directory) / "marker.txt"
            marker.write_text("retained", encoding="utf-8")
            plan["data_paths"] = [str(marker)]
            with patch.object(lifecycle, "_run", return_value=""):
                report = lifecycle.apply_uninstall(plan)
            self.assertTrue(report["ok"])
            marker.unlink()
            with patch.object(lifecycle, "_run", return_value=""):
                report = lifecycle.apply_uninstall(plan)
            self.assertFalse(report["ok"])


class TestCliUpdate(unittest.TestCase):
    def test_parser_supports_all_update_actions(self):
        parser = cli.build_parser()
        self.assertIsNone(parser.parse_args(["update"]).update_action)
        args = parser.parse_args(["update", "rollback", "--to", "0.1.0", "--apply", "--image"])
        self.assertEqual(args.to, "0.1.0")
        self.assertTrue(args.apply)
        self.assertTrue(args.image)
        self.assertEqual(parser.parse_args(["update", "uninstall"]).update_action, "uninstall")

    def test_check_reports_signed_state(self):
        args = cli.build_parser().parse_args(["update", "check"])
        report = {"distro": "kaos-test", "images": {}}
        with (
            patch.object(lifecycle, "load_manifest", return_value=manifest()),
            patch.object(lifecycle, "check", return_value=report),
            redirect_stdout(io.StringIO()) as output,
        ):
            self.assertEqual(cli.cmd_update(args), 0)
        self.assertEqual(json.loads(output.getvalue()), report)

    def test_bare_update_defaults_to_check(self):
        args = cli.build_parser().parse_args(["update"])
        report = {"distro": "kaos-test", "images": {}}
        with (
            patch.object(lifecycle, "load_manifest", return_value=manifest()),
            patch.object(lifecycle, "check", return_value=report),
            redirect_stdout(io.StringIO()) as output,
        ):
            self.assertEqual(cli.cmd_update(args), 0)
        self.assertEqual(json.loads(output.getvalue()), report)

    def test_rollback_is_dry_run_without_apply(self):
        args = cli.build_parser().parse_args(["update", "rollback", "--to", "0.1.0"])
        versions = {"kaos-session": "0.1.0", "kaos-settings": "0.1.0"}
        with (
            patch.object(lifecycle, "load_manifest", return_value=manifest()),
            patch.object(lifecycle, "repository_versions", return_value=versions),
            patch.object(lifecycle, "verify_repository", return_value=True),
            patch.object(lifecycle, "apply_plan") as apply,
            redirect_stdout(io.StringIO()) as output,
        ):
            self.assertEqual(cli.cmd_update(args), 0)
        apply.assert_not_called()
        self.assertIn("Dry run", output.getvalue())

    def test_rollback_applies_with_apply(self):
        args = cli.build_parser().parse_args(["update", "rollback", "--to", "0.1.0", "--apply"])
        versions = {"kaos-session": "0.1.0", "kaos-settings": "0.1.0"}
        with (
            patch.object(lifecycle, "load_manifest", return_value=manifest()),
            patch.object(lifecycle, "repository_versions", return_value=versions),
            patch.object(lifecycle, "verify_repository", return_value=True),
            patch.object(lifecycle, "apply_plan", return_value={"applied": True}) as apply,
            redirect_stdout(io.StringIO()) as output,
        ):
            self.assertEqual(cli.cmd_update(args), 0)
        apply.assert_called_once()
        self.assertTrue(json.loads(output.getvalue())["applied"])

    def test_uninstall_reports_lost_data_as_failure(self):
        args = cli.build_parser().parse_args(["update", "uninstall", "--apply"])
        with (
            patch.object(lifecycle, "load_manifest", return_value=manifest()),
            patch.object(
                lifecycle,
                "apply_uninstall",
                return_value={"applied": True, "ok": False, "data_retained": {"/tmp/x": False}},
            ),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(cli.cmd_update(args), 1)


if __name__ == "__main__":
    unittest.main()
