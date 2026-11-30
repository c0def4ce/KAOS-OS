"""Tests for the KAOS test-stage runner and its result upload."""

from __future__ import annotations

import copy
import datetime as dt
import io
import json
import os
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock
from unittest.mock import patch

from kaos.core import log_report
from tools.test import run as runner

ROOT = runner.ROOT
TOKEN_TEXT = "github_pat_" + "A" * 48


def stage(stage_id: str, lane: str = "light", kind: str = "command") -> dict:
    return {
        "id": stage_id,
        "label": stage_id.upper(),
        "title": f"{stage_id} title",
        "kind": kind,
        "lane": lane,
        "timeout": 60,
        "command": ["{python}", "-c", "pass"],
    }


class TestStageDefinitions(unittest.TestCase):
    def test_shipped_stages_and_release_record_are_valid(self) -> None:
        self.assertEqual(runner.validate_stages(ROOT), [])

    def test_every_stage_has_a_user_facing_label(self) -> None:
        document = runner.load_stages()
        labels = [item["label"] for item in document["stages"]]
        self.assertEqual(len(labels), len(set(labels)))
        self.assertTrue(all(label.startswith("T") for label in labels))

    def test_unknown_stage_is_rejected(self) -> None:
        document = runner.load_stages()
        with self.assertRaisesRegex(ValueError, "unknown stage"):
            runner.select_stages(document, ["static", "nope"])

    def test_release_record_must_stay_non_public(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "docs" / "testing").mkdir(parents=True)
            (root / "docs" / "release").mkdir(parents=True)
            document = runner.load_stages()
            (root / "docs" / "testing" / "stages.json").write_text(
                json.dumps(document), encoding="utf-8"
            )
            record = json.loads(
                (ROOT / "docs" / "release" / "test-stage.json").read_text(encoding="utf-8")
            )
            record["release_ready"] = True
            (root / "docs" / "release" / "test-stage.json").write_text(
                json.dumps(record), encoding="utf-8"
            )
            issues = runner.validate_stages(root)
        self.assertTrue(any("not release_ready" in issue for issue in issues))

    def test_missing_command_script_is_reported(self) -> None:
        document = copy.deepcopy(runner.load_stages())
        document["stages"][0]["command"] = ["{python}", "tools/ci/does_not_exist.py"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "docs" / "testing").mkdir(parents=True)
            (root / "docs" / "testing" / "stages.json").write_text(
                json.dumps(document), encoding="utf-8"
            )
            issues = runner.validate_stages(root)
        self.assertTrue(any("missing tools/ci/does_not_exist.py" in issue for issue in issues))


class TestSkipAndFailure(unittest.TestCase):
    def test_boot_stage_skips_without_local_image(self) -> None:
        boot = next(
            item for item in runner.load_stages()["stages"] if item["id"] == "boot-live"
        )
        with tempfile.TemporaryDirectory() as directory:
            reason = runner.prerequisite_skip(boot, Path(directory))
        self.assertIn("local image absent", reason)

    def test_boot_stage_on_windows_needs_a_distribution(self) -> None:
        boot = next(
            item for item in runner.load_stages()["stages"] if item["id"] == "boot-live"
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image = root / boot["image"]
            image.parent.mkdir(parents=True)
            image.write_bytes(b"x")
            with (
                patch.dict(os.environ, {}, clear=True),
                patch.object(runner.os, "name", "nt"),
                patch.object(runner.shutil, "which", return_value="C:/Windows/wsl.exe"),
            ):
                reason = runner.prerequisite_skip(boot, root)
        self.assertIn(runner.DISTRO_ENV, reason)

    def test_skipped_stage_is_not_a_failure(self) -> None:
        with patch.object(runner, "prerequisite_skip", return_value="absent"):
            result = runner.run_stage(stage("boot-x", lane="boot", kind="boot"))
        self.assertEqual(result["status"], "skip")
        report = runner.build_report(
            [result], "1.0.0-test.1", dt.datetime.now(dt.timezone.utc), "abc1234", False
        )
        self.assertEqual(report["overall"], "pass-with-skips")
        self.assertEqual(runner.exit_code_for(report), runner.EXIT_PASSED)

    def test_failed_stage_fails_the_run(self) -> None:
        with patch.object(runner, "run_process", return_value=(1, "boom")):
            result = runner.run_stage(stage("static"))
        self.assertEqual(result["status"], "fail")
        report = runner.build_report(
            [result], "1.0.0-test.1", dt.datetime.now(dt.timezone.utc), "abc1234", False
        )
        self.assertEqual(report["overall"], "fail")
        self.assertEqual(runner.exit_code_for(report), runner.EXIT_FAILED)

    def test_output_is_redacted_before_it_is_recorded(self) -> None:
        output = f"probe ok token {TOKEN_TEXT} at /home/alice/private"
        with patch.object(runner, "run_process", return_value=(0, output)):
            result = runner.run_stage(stage("static"))
        self.assertNotIn(TOKEN_TEXT, result["output_tail"])
        self.assertEqual(result["status"], "pass")


class TestScheduling(unittest.TestCase):
    def test_light_stages_run_concurrently_and_boot_stages_in_order(self) -> None:
        order: list[str] = []
        stages = [
            stage("a", lane="light"),
            stage("boot-1", lane="boot", kind="boot"),
            stage("b", lane="light"),
            stage("boot-2", lane="boot", kind="boot"),
        ]

        def fake_run(item: dict, root: Path = ROOT) -> dict:
            order.append(item["id"])
            return {"id": item["id"], "label": item["label"], "title": "", "lane": item["lane"],
                    "status": "pass", "duration_s": 0.0, "reason": "", "output_tail": ""}

        with patch.object(runner, "run_stage", side_effect=fake_run):
            results = runner.run_stages(stages, ROOT)

        self.assertEqual([item["id"] for item in results], ["a", "boot-1", "b", "boot-2"])
        self.assertLess(order.index("boot-1"), order.index("boot-2"))
        self.assertEqual(sorted(order), sorted(item["id"] for item in stages))

    def test_export_stage_extracts_committed_tree_and_runs_both_checks(self) -> None:
        seen: list[list[str]] = []

        def fake_process(argv: list[str], cwd: Path, timeout: int) -> tuple[int, str]:
            seen.append(argv)
            return 0, "ok"

        export = stage("export")
        export["kind"] = "export"
        with (
            patch.object(runner, "run_process", side_effect=fake_process),
            patch.object(
                runner.subprocess,
                "run",
                return_value=runner.subprocess.CompletedProcess(
                    ["git"], 0, stdout=_empty_tar(), stderr=b""
                ),
            ),
        ):
            code, output = runner.run_export(export, ROOT)
        self.assertEqual(code, 0)
        self.assertIn("== validate ==", output)
        self.assertIn("== unit ==", output)
        self.assertEqual(len(seen), 2)


def _empty_tar() -> bytes:
    import tarfile

    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tree:
        info = tarfile.TarInfo("README.md")
        payload = b"clean\n"
        info.size = len(payload)
        tree.addfile(info, io.BytesIO(payload))
    return buffer.getvalue()


class TestUploadCompletion(unittest.TestCase):
    def run_cli(self, argv: list[str], env: dict[str, str], results_dir: Path,
                report_overall: str = "pass") -> tuple[int, str]:
        results = [
            {"id": "static", "label": "T0 static", "title": "t", "lane": "light",
             "status": "pass" if report_overall == "pass" else "fail",
             "duration_s": 0.1, "reason": "", "output_tail": ""}
        ]
        output = io.StringIO()
        with (
            patch.dict(os.environ, env, clear=True),
            patch.object(runner, "run_stages", return_value=results),
            patch.object(runner, "git_state", return_value=("a" * 40, False)),
            patch.object(runner, "results_directory", return_value=results_dir),
            redirect_stdout(output),
        ):
            code = runner.main(argv)
        return code, output.getvalue()

    def test_upload_is_the_default_completion_step(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.object(runner.log_report, "resolve_repo", return_value="owner/repo"),
                patch.object(
                    runner.log_report,
                    "upload_report",
                    return_value={"content": {"html_url": "https://github.test/r.json"}},
                ) as upload,
            ):
                code, output = self.run_cli(
                    ["--stages", "static"],
                    {log_report.TOKEN_ENV: "ghp_token"},
                    Path(directory),
                )
        self.assertEqual(code, runner.EXIT_PASSED)
        self.assertIn("Uploaded: https://github.test/r.json", output)
        path = upload.call_args.args[2]
        self.assertTrue(path.startswith("test-results/"))
        self.assertEqual(upload.call_args.args[3], "main")
        self.assertIn("Add KAOS test results", upload.call_args.kwargs["message"])

    def test_missing_token_keeps_results_and_exits_visibly(self) -> None:
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(runner, "resolve_token", return_value=""),
        ):
            code, output = self.run_cli(["--stages", "static"], {}, Path(directory))
            kept = list(Path(directory).glob("kaos-test-*.json"))
        self.assertEqual(code, runner.EXIT_NOT_UPLOADED)
        self.assertIn(log_report.TOKEN_ENV, output)
        self.assertEqual(len(kept), 1)

    def test_token_falls_back_to_user_scope_on_windows(self) -> None:
        fake = types.ModuleType("winreg")
        fake.HKEY_CURRENT_USER = object()
        fake.OpenKey = mock.MagicMock()
        fake.OpenKey.return_value.__enter__.return_value = object()
        fake.QueryValueEx = mock.MagicMock(return_value=("ghp_user_scope", 1))
        with (
            patch.dict(os.environ, {}, clear=True),
            patch.dict(sys.modules, {"winreg": fake}),
            patch.object(runner.os, "name", "nt"),
        ):
            self.assertEqual(runner.resolve_token(), "ghp_user_scope")

    def test_environment_token_takes_precedence(self) -> None:
        with patch.dict(os.environ, {log_report.TOKEN_ENV: " ghp_env "}, clear=True):
            self.assertEqual(runner.resolve_token(), "ghp_env")

    def test_local_only_never_uploads(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(runner.log_report, "upload_report") as upload:
                code, _ = self.run_cli(
                    ["--stages", "static", "--local-only"],
                    {log_report.TOKEN_ENV: "ghp_token"},
                    Path(directory),
                )
        self.assertEqual(code, runner.EXIT_PASSED)
        upload.assert_not_called()

    def test_upload_failure_is_a_distinct_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.object(runner.log_report, "resolve_repo", return_value="owner/repo"),
                patch.object(
                    runner.log_report,
                    "upload_report",
                    side_effect=log_report.ReportError("GitHub upload failed (HTTP 422)"),
                ),
            ):
                code, output = self.run_cli(
                    ["--stages", "static"], {log_report.TOKEN_ENV: "ghp_token"}, Path(directory)
                )
        self.assertEqual(code, runner.EXIT_UPLOAD_FAILED)
        self.assertIn("Upload failed", output)

    def test_failed_tests_still_upload_and_report_failure(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch.object(runner.log_report, "resolve_repo", return_value="owner/repo"),
                patch.object(
                    runner.log_report,
                    "upload_report",
                    return_value={"content": {"html_url": "https://github.test/r.json"}},
                ) as upload,
            ):
                code, _ = self.run_cli(
                    ["--stages", "static"],
                    {log_report.TOKEN_ENV: "ghp_token"},
                    Path(directory),
                    report_overall="fail",
                )
        self.assertEqual(code, runner.EXIT_FAILED)
        upload.assert_called_once()

    def test_uploaded_report_contains_no_token(self) -> None:
        report = runner.build_report(
            [{"id": "static", "label": "T0 static", "title": "t", "lane": "light",
              "status": "pass", "duration_s": 0.1, "reason": "",
              "output_tail": f"leak {TOKEN_TEXT}"}],
            "1.0.0-test.1",
            dt.datetime(2026, 11, 30, 12, 0, tzinfo=dt.timezone.utc),
            "a" * 40,
            False,
        )
        rendered = json.dumps(report)
        self.assertNotIn(TOKEN_TEXT, rendered)
        self.assertEqual(report["schema"], "kaos-test-results/1")
        self.assertEqual(report["run_id"], "20261130T120000Z-aaaaaaa")
        self.assertFalse(report["dirty"])


if __name__ == "__main__":
    unittest.main()
