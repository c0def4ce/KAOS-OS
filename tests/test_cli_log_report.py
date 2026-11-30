"""Tests for the KAOS diagnostic log report command."""

from __future__ import annotations

import base64
import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from kaos.core import cli, log_report
from kaos.core.config import KAOSConfig


class FakeResponse:
    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> bool:
        return False


class TestLogReportCommand(unittest.TestCase):
    def test_parser_accepts_report_and_alias(self) -> None:
        standard = cli.build_parser().parse_args(["log", "report", "--upload"])
        alias = cli.build_parser().parse_args(["log", "-report", "--upload"])
        self.assertEqual(standard.log_args, ["report", "--upload"])
        self.assertEqual(alias.log_args, ["-report", "--upload"])

    def test_parse_log_args_requires_an_action(self) -> None:
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                log_report.parse_log_args([])
        self.assertEqual(raised.exception.code, 2)

    def test_parse_log_args_accepts_alias_and_options(self) -> None:
        args = log_report.parse_log_args(
            [
                "-report",
                "--upload",
                "--output",
                "report.json",
                "--repo",
                "owner/repo",
                "--issues-dir",
                "issues/diagnostics",
            ]
        )
        self.assertTrue(args.flag_report)
        self.assertTrue(args.upload)
        self.assertEqual(args.output, "report.json")
        self.assertEqual(args.repo, "owner/repo")
        self.assertEqual(args.issues_dir, "issues/diagnostics")

    def test_redact_text_hides_secrets_paths_and_emails(self) -> None:
        with patch.object(Path, "home", return_value=Path("/home/tester")):
            result = log_report.redact_text(
                "token=supersecret /home/tester/.config/kaos user@example.test"
            )
        self.assertNotIn("supersecret", result)
        self.assertNotIn("/home/tester", result)
        self.assertNotIn("user@example.test", result)
        self.assertIn("<redacted>", result)
        self.assertIn("<email-redacted>", result)

    def test_redact_text_hides_bare_github_tokens_and_bearer_headers(self) -> None:
        fine_grained = "github_pat_" + "A" * 48
        classic = "ghp_" + "B" * 36
        result = log_report.redact_text(
            f"seen {fine_grained} and authorization: Bearer {classic}"
        )
        self.assertNotIn(fine_grained, result)
        self.assertNotIn(classic, result)
        self.assertIn("Bearer <redacted>", result)

    def test_redact_text_hides_embedded_url_userinfo(self) -> None:
        result = log_report.redact_text(
            "probe http://user:secret@private.example/path failed"
        )
        self.assertNotIn("user:secret@", result)
        self.assertIn("http://<redacted>@", result)

    def test_fetch_json_error_is_redacted(self) -> None:
        with patch.object(
            log_report.urllib.request,
            "urlopen",
            side_effect=OSError("probe http://user:secret@private.example/path failed"),
        ):
            result = log_report.fetch_json(
                "http://user:secret@private.example/v0/gpu"
            )
        self.assertFalse(result["ok"])
        self.assertNotIn("secret", result["error"])
        self.assertIn("<redacted>", result["error"])

    def test_fetch_json_redacts_nested_document(self) -> None:
        token_text = "github_pat_" + "A" * 48
        payload = {"devices": [{"path": f"/home/alice/{token_text}"}]}
        with (
            patch.object(log_report, "_home_dir", return_value="/home/alice"),
            patch.object(
                log_report.urllib.request,
                "urlopen",
                return_value=FakeResponse(payload),
            ),
        ):
            result = log_report.fetch_json("http://127.0.0.1:7610/v0/gpu")
        self.assertTrue(result["ok"])
        rendered = json.dumps(result)
        self.assertNotIn("/home/alice", rendered)
        self.assertNotIn(token_text, rendered)
        self.assertIn("~/<redacted>", rendered)

    def test_safe_command_error_is_redacted(self) -> None:
        with patch.object(
            log_report.subprocess,
            "run",
            side_effect=OSError("probe http://user:secret@private.example/path failed"),
        ):
            result = log_report.safe_command(["probe"])
        self.assertFalse(result["ok"])
        self.assertNotIn("secret", result["error"])
        self.assertIn("<redacted>", result["error"])

    def test_run_doctor_error_is_redacted(self) -> None:
        with patch.object(
            log_report.subprocess,
            "run",
            side_effect=OSError("probe http://user:secret@private.example/path failed"),
        ):
            result = log_report.run_doctor("http://127.0.0.1:7610")
        self.assertFalse(result["ok"])
        self.assertNotIn("secret", result["error"])
        self.assertIn("<redacted>", result["error"])

    def test_run_doctor_redacts_nested_report_strings(self) -> None:
        token_text = "github_pat_" + "A" * 48
        completed = subprocess.CompletedProcess(
            ["doctor"],
            0,
            stdout=json.dumps({"checks": [{"detail": token_text}]}),
            stderr="",
        )
        with patch.object(log_report.subprocess, "run", return_value=completed):
            result = log_report.run_doctor("http://127.0.0.1:7610")
        self.assertTrue(result["ok"])
        rendered = json.dumps(result)
        self.assertNotIn(token_text, rendered)
        self.assertIn("<redacted>", rendered)

    def test_parser_does_not_expose_a_token_option(self) -> None:
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                log_report.parse_log_args(["report", "--token", "secret"])
        self.assertEqual(raised.exception.code, 2)

    def test_collect_report_includes_redacted_sections(self) -> None:
        config = KAOSConfig(
            adapter="wsl", model_dir="/home/tester/models", telemetry=False
        )
        with (
            patch.object(log_report, "load_config", return_value=config),
            patch.object(log_report, "detect_adapter", return_value="wsl"),
            patch.object(log_report, "read_os_release", return_value="26.04.1"),
            patch.object(log_report, "kernel_release", return_value="6.6.0"),
            patch.object(
                log_report,
                "fetch_json",
                return_value={"ok": True, "document": {"adapter": "wsl"}},
            ),
            patch.object(
                log_report,
                "run_doctor",
                return_value={"ok": True, "report": {"checks": []}},
            ),
            patch.object(log_report, "command_available", return_value=True),
            patch.object(
                log_report, "safe_command", return_value={"ok": True, "output": "ok"}
            ),
        ):
            report = log_report.collect_report("http://127.0.0.1:7610")

        self.assertEqual(report["schema"], "kaos-log-report/1")
        self.assertEqual(report["host"]["adapter"], "wsl")
        self.assertEqual(report["kaos"]["api"]["gpu"]["ok"], True)
        self.assertEqual(report["doctor"]["report"]["checks"], [])
        self.assertIn("hardware", report)
        self.assertIn("loginctl", report["session"])
        self.assertIn("secure_boot", report["session"])
        self.assertNotIn("KAOS_GITHUB_TOKEN", str(report))

    def test_collect_report_records_environment_presence_not_values(self) -> None:
        config = KAOSConfig(
            adapter="wsl", model_dir="/home/tester/models", telemetry=False
        )
        fake_token = "ghp_" + "C" * 36
        with (
            patch.dict(
                os.environ,
                {"DISPLAY": "/secret/display", "KAOS_GITHUB_TOKEN": fake_token},
                clear=False,
            ),
            patch.object(log_report, "load_config", return_value=config),
            patch.object(log_report, "detect_adapter", return_value="wsl"),
            patch.object(log_report, "read_os_release", return_value="26.04.1"),
            patch.object(log_report, "kernel_release", return_value="6.6.0"),
            patch.object(log_report, "fetch_json", return_value={"ok": True}),
            patch.object(log_report, "run_doctor", return_value={"ok": True}),
            patch.object(log_report, "command_available", return_value=False),
        ):
            report = log_report.collect_report("http://127.0.0.1:7610")

        rendered = json.dumps(report)
        self.assertTrue(report["session"]["environment_flags"]["DISPLAY"])
        self.assertNotIn("/secret/display", rendered)
        self.assertNotIn(fake_token, rendered)
        self.assertEqual(len(report["session"]["environment_flags"]), 5)

    def test_write_report_creates_json_file(self) -> None:
        report = {"schema": "kaos-log-report/1", "generated_at": "2026-11-30T00:00:00+00:00"}
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "nested" / "report.json"
            result = log_report.write_report(report, target)
            self.assertEqual(result, target)
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), report)

    def test_github_report_path_is_date_partitioned(self) -> None:
        path = log_report.github_report_path(
            "issues", "kaos-log-1.json", "2026-11-30T05:40:22+00:00"
        )
        self.assertEqual(path, "issues/2026-11-30/kaos-log-1.json")
        with self.assertRaises(log_report.ReportError):
            log_report.github_report_path("../secrets", "x.json", "2026-11-30T00:00:00")

    def test_github_report_path_rejects_dot_filename(self) -> None:
        with self.assertRaises(log_report.ReportError):
            log_report.github_report_path(
                "issues", "..", "2026-11-30T05:40:22+00:00"
            )

    def test_resolve_repo_reads_github_remote(self) -> None:
        with (
            patch.dict(os.environ, {}, clear=True),
            patch.object(log_report, "command_available", return_value=True),
            patch.object(
                log_report,
                "safe_command",
                return_value={"ok": True, "output": "https://github.com/c0def4ce/KAOS-OS.git"},
            ),
        ):
            self.assertEqual(log_report.resolve_repo(), "c0def4ce/KAOS-OS")

    def test_resolve_repo_precedence(self) -> None:
        remote = {"ok": True, "output": "git@github.com:remote/repo.git"}
        with (
            patch.dict(
                os.environ,
                {
                    "KAOS_ISSUES_REPO": "issues/repo",
                    "KAOS_GITHUB_REPO": "github/repo",
                },
                clear=True,
            ),
            patch.object(log_report, "command_available", return_value=True),
            patch.object(log_report, "safe_command", return_value=remote),
        ):
            self.assertEqual(log_report.resolve_repo("explicit/repo"), "explicit/repo")
            self.assertEqual(log_report.resolve_repo(), "issues/repo")

        with (
            patch.dict(os.environ, {"KAOS_GITHUB_REPO": "github/repo"}, clear=True),
            patch.object(log_report, "command_available", return_value=True),
            patch.object(log_report, "safe_command", return_value=remote),
        ):
            self.assertEqual(log_report.resolve_repo(), "github/repo")

        with (
            patch.dict(os.environ, {}, clear=True),
            patch.object(log_report, "command_available", return_value=True),
            patch.object(log_report, "safe_command", return_value=remote),
        ):
            self.assertEqual(log_report.resolve_repo(), "remote/repo")

    def test_resolve_repo_ignores_non_github_remote(self) -> None:
        with (
            patch.dict(os.environ, {}, clear=True),
            patch.object(log_report, "command_available", return_value=True),
            patch.object(
                log_report,
                "safe_command",
                return_value={
                    "ok": True,
                    "output": "git@private.example.com:team/private.git",
                },
            ),
        ):
            self.assertEqual(log_report.resolve_repo(), log_report.DEFAULT_REPO)
        with self.assertRaises(log_report.ReportError):
            log_report.validate_repo("https://private.example.com/team/repo")

    def test_validate_repo_rejects_dot_segments(self) -> None:
        for value in ("owner/..", "../repo", "./repo", "owner/."):
            with self.subTest(value=value), self.assertRaises(log_report.ReportError):
                log_report.validate_repo(value)

    def test_upload_report_sends_authenticated_request(self) -> None:
        report = {
            "schema": "kaos-log-report/1",
            "generated_at": "2026-11-30T05:40:22+00:00",
        }
        captured: dict[str, object] = {}

        def fake_urlopen(request, timeout=None):
            captured["request"] = request
            captured["timeout"] = timeout
            return FakeResponse(
                {
                    "content": {"html_url": "https://github.test/report.json"},
                    "commit": {"sha": "abc123"},
                }
            )

        with patch.object(log_report.urllib.request, "urlopen", side_effect=fake_urlopen):
            result = log_report.upload_report(
                report, "owner/repo", "issues/2026-11-30/report.json", "main", "ghp_token"
            )

        request = captured["request"]
        self.assertEqual(request.get_method(), "PUT")
        self.assertEqual(
            request.full_url,
            "https://api.github.com/repos/owner/repo/contents/issues/2026-11-30/report.json",
        )
        self.assertEqual(request.get_header("Authorization"), "Bearer ghp_token")
        body = request.data.decode("utf-8")
        self.assertNotIn("ghp_token", body)
        decoded = base64.b64decode(json.loads(body)["content"])
        self.assertEqual(json.loads(decoded), report)
        self.assertEqual(result["commit"]["sha"], "abc123")

    def test_upload_report_requires_token(self) -> None:
        with self.assertRaisesRegex(log_report.ReportError, "KAOS_GITHUB_TOKEN"):
            log_report.upload_report({}, "owner/repo", "issues/report.json", "main", "")

    def test_upload_report_rejects_dot_path_filename(self) -> None:
        for path in ("..", "issues/2026-11-30/..", "issues/2026-11-30/."):
            with self.subTest(path=path):
                with self.assertRaisesRegex(log_report.ReportError, "invalid report path"):
                    log_report.upload_report(
                        {}, "owner/repo", path, "main", "ghp_token"
                    )

    def test_upload_report_rejects_dot_branch(self) -> None:
        with self.assertRaisesRegex(log_report.ReportError, "invalid branch"):
            log_report.upload_report(
                {}, "owner/repo", "issues/report.json", "..", "ghp_token"
            )

    def test_cmd_log_is_local_only_without_upload(self) -> None:
        report = {
            "schema": "kaos-log-report/1",
            "generated_at": "2026-11-30T05:40:22+00:00",
        }
        for spelling in ("report", "-report"):
            with self.subTest(spelling=spelling):
                args = cli.build_parser().parse_args(["log", spelling])
                output = io.StringIO()
                with (
                    patch.dict(
                        os.environ, {"KAOS_GITHUB_TOKEN": "ghp_token"}, clear=True
                    ),
                    patch.object(log_report, "collect_report", return_value=report),
                    patch.object(
                        log_report, "write_report", return_value=Path("report.json")
                    ),
                    patch.object(log_report, "resolve_repo") as resolve,
                    patch.object(log_report, "upload_report") as upload,
                    redirect_stdout(output),
                ):
                    self.assertEqual(cli.cmd_log(args), 0)

                resolve.assert_not_called()
                upload.assert_not_called()
                self.assertIn("Report written: report.json", output.getvalue())
                self.assertIn("Dry run: pass --upload", output.getvalue())

    def test_cmd_log_uploads_when_token_is_present(self) -> None:
        report = {
            "schema": "kaos-log-report/1",
            "generated_at": "2026-11-30T05:40:22+00:00",
        }
        args = cli.build_parser().parse_args(["log", "report", "--upload"])
        output = io.StringIO()
        with (
            patch.dict(os.environ, {"KAOS_GITHUB_TOKEN": "ghp_token"}, clear=True),
            patch.object(log_report, "collect_report", return_value=report),
            patch.object(log_report, "write_report", return_value=Path("report.json")),
            patch.object(log_report, "resolve_repo", return_value="owner/repo"),
            patch.object(
                log_report,
                "github_report_path",
                return_value="issues/2026-11-30/report.json",
            ),
            patch.object(
                log_report,
                "upload_report",
                return_value={
                    "content": {"html_url": "https://github.test/report.json"},
                    "commit": {"sha": "abc123"},
                },
            ) as upload,
            redirect_stdout(output),
        ):
            self.assertEqual(cli.cmd_log(args), 0)

        self.assertEqual(upload.call_args.args[1], "owner/repo")
        self.assertEqual(upload.call_args.args[2], "issues/2026-11-30/report.json")
        self.assertIn("Uploaded: https://github.test/report.json", output.getvalue())
        self.assertIn("Commit: abc123", output.getvalue())

    def test_cmd_log_redacts_upload_response_output(self) -> None:
        token_text = "github_pat_" + "A" * 48
        report = {
            "schema": "kaos-log-report/1",
            "generated_at": "2026-11-30T05:40:22+00:00",
        }
        args = cli.build_parser().parse_args(["log", "report", "--upload"])
        output = io.StringIO()
        with (
            patch.dict(os.environ, {"KAOS_GITHUB_TOKEN": "ghp_token"}, clear=True),
            patch.object(log_report, "collect_report", return_value=report),
            patch.object(log_report, "write_report", return_value=Path("report.json")),
            patch.object(log_report, "resolve_repo", return_value="owner/repo"),
            patch.object(
                log_report,
                "github_report_path",
                return_value="issues/2026-11-30/report.json",
            ),
            patch.object(
                log_report,
                "upload_report",
                return_value={
                    "content": {"html_url": f"https://github.test/{token_text}"},
                    "commit": {"sha": token_text},
                },
            ),
            redirect_stdout(output),
        ):
            self.assertEqual(cli.cmd_log(args), 0)

        self.assertNotIn(token_text, output.getvalue())
        self.assertIn("<redacted>", output.getvalue())

    def test_cmd_log_redacts_local_report_path(self) -> None:
        report = {
            "schema": "kaos-log-report/1",
            "generated_at": "2026-11-30T05:40:22+00:00",
        }
        args = cli.build_parser().parse_args(["log", "report"])
        output = io.StringIO()
        with (
            patch.dict(os.environ, {}, clear=True),
            patch.object(log_report, "_home_dir", return_value="/home/alice"),
            patch.object(log_report, "collect_report", return_value=report),
            patch.object(
                log_report,
                "write_report",
                return_value=Path("/home/alice/.config/kaos/logs/report.json"),
            ),
            redirect_stdout(output),
        ):
            self.assertEqual(cli.cmd_log(args), 0)

        self.assertIn("Report written: ~/.config/kaos/logs/report.json", output.getvalue())
        self.assertNotIn("/home/alice", output.getvalue())

    def test_cmd_log_redacts_report_error_output(self) -> None:
        token_text = "github_pat_" + "A" * 48
        args = cli.build_parser().parse_args(["log", "report", "--upload"])
        with (
            patch.dict(os.environ, {"KAOS_GITHUB_TOKEN": "ghp_token"}, clear=True),
            patch.object(log_report, "collect_report", return_value={}),
            patch.object(log_report, "write_report", return_value=Path("report.json")),
            patch.object(
                log_report,
                "resolve_repo",
                side_effect=log_report.ReportError(
                    f"invalid GitHub repository: owner/{token_text}"
                ),
            ),
        ):
            with self.assertRaises(cli.CLIError) as raised:
                cli.cmd_log(args)

        self.assertNotIn(token_text, str(raised.exception))
        self.assertIn("<redacted>", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
