"""Collect and upload KAOS diagnostic log reports.

The report is intentionally opt-in for upload and never includes raw
environment dumps, credentials, agent audit data or journal files. Secrets
are read only from ``KAOS_GITHUB_TOKEN`` and are never written to the report.
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict
from pathlib import Path
from typing import Any

from kaos.connect.paths import default_config_dir
from kaos.core.config import KAOSConfig, config_path, load_config
from kaos.platform import detect_adapter, kernel_release, read_os_release

SCHEMA = "kaos-log-report/1"
DEFAULT_ISSUES_DIR = "issues"
DEFAULT_BRANCH = "main"
DEFAULT_REPO = "c0def4ce/KAOS-OS"
TOKEN_ENV = "KAOS_GITHUB_TOKEN"
REPO_ENV = "KAOS_ISSUES_REPO"

REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
SEGMENT_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
SENSITIVE_RE = re.compile(
    r"(?i)\b(token|secret|password|passwd|api[_-]?key)=[^\s]+"
)
GITHUB_TOKEN_RE = re.compile(
    r"\b(?:github_pat_[A-Za-z0-9_]{20,}|gh[pousr]_[A-Za-z0-9]{20,})\b"
)
BEARER_RE = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]+=*")
USERINFO_RE = re.compile(r"(https?://)[^/@\s]+@")


class ReportError(Exception):
    """Raised when a report cannot be written or uploaded."""


def build_log_parser() -> argparse.ArgumentParser:
    """Parser for the arguments after ``kaos log``.

    ``-report`` is accepted as an alias for ``report`` because that spelling
    was requested for the CLI. It is parsed here, after the outer parser has
    selected the ``log`` command, so it does not collide with argparse's
    normal option handling.
    """

    parser = argparse.ArgumentParser(
        prog="kaos log",
        description="create a KAOS diagnostic report and optionally upload it",
    )
    parser.add_argument(
        "-report",
        "--report",
        dest="flag_report",
        action="store_true",
        help="alias for the report action",
    )
    parser.add_argument("action", nargs="?", choices=["report"])
    parser.add_argument("--output", help="local JSON destination")
    parser.add_argument("--upload", action="store_true", help="upload to GitHub")
    parser.add_argument("--repo", help="owner/name override for the GitHub repository")
    parser.add_argument("--branch", default=DEFAULT_BRANCH, help="upload branch")
    parser.add_argument(
        "--issues-dir",
        default=DEFAULT_ISSUES_DIR,
        help=f"repository directory for reports (default: {DEFAULT_ISSUES_DIR})",
    )
    return parser


def parse_log_args(argv: list[str]) -> argparse.Namespace:
    parser = build_log_parser()
    args = parser.parse_args(argv)
    if args.action != "report" and not args.flag_report:
        parser.error("a log action is required: report (or -report)")
    return args


def _home_dir() -> str:
    """Return the normalized home directory, if the environment exposes one."""

    try:
        return str(Path.home()).replace("\\", "/").rstrip("/")
    except (OSError, RuntimeError):
        return ""


def redact_path(value: str | Path) -> str:
    text = str(value).replace("\\", "/")
    home = _home_dir()
    if home and text.startswith(home):
        return "~" + text[len(home) :]
    return text


def redact_text(value: str) -> str:
    text = str(value).replace("\\", "/")
    home = _home_dir()
    if home:
        text = text.replace(home, "~")
    text = USERINFO_RE.sub(r"\1<redacted>@", text)
    text = SENSITIVE_RE.sub(r"\1=<redacted>", text)
    text = GITHUB_TOKEN_RE.sub("<redacted>", text)
    text = BEARER_RE.sub("Bearer <redacted>", text)
    return EMAIL_RE.sub("<email-redacted>", text)


def redact_data(value: Any) -> Any:
    """Return a copy of JSON-like data with every nested string redacted."""

    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        return {key: redact_data(item) for key, item in value.items()}
    if isinstance(value, list):
        return [redact_data(item) for item in value]
    return value


def redact_config(config: KAOSConfig) -> dict[str, Any]:
    data = asdict(config)
    for key in ("model_dir", "shared_dirs_file", "api_url"):
        if data.get(key):
            data[key] = redact_text(data[key])
    return data


def fetch_json(url: str, timeout: float = 3.0) -> dict[str, Any]:
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return {"ok": True, "document": redact_data(json.loads(response.read()))}
    except urllib.error.HTTPError as error:
        return {"ok": False, "error": f"HTTP {error.code}"}
    except (OSError, ValueError) as error:
        return {"ok": False, "error": redact_text(str(error))}


def safe_command(args: list[str], timeout: float = 5.0) -> dict[str, Any]:
    result: dict[str, Any] = {"command": " ".join(args)}
    try:
        completed = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as error:
        result.update(ok=False, error=redact_text(str(error)))
        return result
    output = (completed.stdout or completed.stderr).replace("\x00", "").strip()
    result.update(
        ok=completed.returncode == 0,
        exit_code=completed.returncode,
        output=redact_text(output)[:8000],
    )
    return result


def command_available(name: str) -> bool:
    return shutil.which(name) is not None


def run_doctor(api_url: str) -> dict[str, Any]:
    script = Path(__file__).resolve().parents[2] / "tools" / "doctor" / "kaos_doctor.py"
    if not script.is_file():
        return {"ok": False, "error": f"doctor script not found: {script}"}
    try:
        completed = subprocess.run(
            [sys.executable, str(script), "--json", "--api-url", api_url],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as error:
        return {"ok": False, "error": redact_text(str(error))}
    if not completed.stdout.strip():
        return {
            "ok": False,
            "error": redact_text(completed.stderr.strip())[:2000] or "no doctor output",
        }
    try:
        report = json.loads(completed.stdout)
    except json.JSONDecodeError as error:
        return {"ok": False, "error": f"invalid doctor JSON: {redact_text(str(error))}"}
    return {
        "ok": True,
        "exit_code": completed.returncode,
        "report": redact_data(report),
    }


def collect_hardware() -> dict[str, Any]:
    """Collect CPU/GPU/memory/storage evidence without usernames or serials."""

    hardware: dict[str, Any] = {}
    if command_available("lscpu"):
        hardware["cpu"] = safe_command(["lscpu", "-J"])
    if command_available("lspci"):
        hardware["pci"] = safe_command(["lspci", "-nn"])
    if sys.platform == "win32" and command_available("powershell.exe"):
        queries = {
            "cpu": "(Get-CimInstance Win32_Processor).Name",
            "gpu": "(Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name) -join '; '",
            "memory": "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory",
            "storage": "(Get-CimInstance Win32_DiskDrive | ForEach-Object { \"$($_.Model):$($_.Size)\" }) -join '; '",
        }
        for name, query in queries.items():
            hardware[f"windows_{name}"] = safe_command(
                ["powershell.exe", "-NoProfile", "-Command", query]
            )
    return hardware


def collect_report(api_url: str) -> dict[str, Any]:
    """Collect a structured, redacted diagnostic report from the local host."""

    generated_at = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    config = load_config()
    base = api_url.rstrip("/")
    adapter = detect_adapter()

    api: dict[str, Any] = {}
    for name, path in (
        ("capabilities", "/v0/capabilities"),
        ("system_info", "/v0/system/info"),
        ("gpu", "/v0/gpu"),
    ):
        api[name] = fetch_json(base + path)

    session: dict[str, Any] = {
        "environment_flags": {
            name: bool(os.environ.get(name))
            for name in (
                "DISPLAY",
                "WAYLAND_DISPLAY",
                "XDG_SESSION_ID",
                "XDG_CURRENT_DESKTOP",
                "WSL_DISTRO_NAME",
            )
        }
    }
    if command_available("loginctl"):
        session["loginctl"] = safe_command(["loginctl", "list-sessions", "--no-legend"])
    if command_available("mokutil"):
        session["secure_boot"] = safe_command(["mokutil", "--sb-state"])
    elif sys.platform == "win32" and command_available("powershell.exe"):
        session["secure_boot"] = safe_command(
            [
                "powershell.exe",
                "-NoProfile",
                "-Command",
                "try { Confirm-SecureBootUEFI } catch { 'unavailable' }",
            ]
        )
    if command_available("systemctl"):
        session["systemd"] = safe_command(["systemctl", "is-system-running"])
    if command_available("wsl.exe"):
        session["wsl"] = safe_command(["wsl.exe", "--version"])

    packages: dict[str, Any] = {}
    if command_available("dpkg-query"):
        packages["desktop"] = safe_command(
            [
                "dpkg-query",
                "-W",
                "-f=${Package} ${Version}\\n",
                "kaos-session",
                "kaos-settings",
                "kaos-session-data",
            ]
        )

    return {
        "schema": SCHEMA,
        "generated_at": generated_at,
        "tool": {
            "command": "python -m kaos log report",
            "python": platform.python_version(),
        },
        "host": {
            "adapter": adapter,
            "system": platform.system(),
            "release": platform.release(),
            "version": platform.version(),
            "machine": platform.machine(),
            "architecture": platform.architecture()[0],
            "os_release": read_os_release(),
            "kernel_release": kernel_release(),
        },
        "kaos": {
            "config": redact_config(config),
            "config_path": redact_path(config_path()),
            "revision": (
                safe_command(["git", "rev-parse", "--short", "HEAD"]).get("output")
                if command_available("git")
                else None
            ),
            "api": api,
        },
        "doctor": run_doctor(api_url),
        "hardware": collect_hardware(),
        "session": session,
        "packages": packages,
        "redaction": {
            "policy": (
                "No raw environment, token, agent audit or journal data is collected. "
                "Home paths, URLs with user info, secrets and email addresses are redacted."
            )
        },
    }


def report_filename(report: dict[str, Any]) -> str:
    stamp = report.get("generated_at", "unknown").replace(":", "-").replace("+", "-")
    adapter = report.get("host", {}).get("adapter", "unknown")
    return f"kaos-log-{stamp}-{adapter}.json"


def write_report(report: dict[str, Any], output: str | Path | None = None) -> Path:
    destination = Path(output) if output else (
        Path(os.environ.get("KAOS_LOG_DIR", str(default_config_dir() / "logs")))
        / report_filename(report)
    )
    destination = destination.expanduser()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return destination


def validate_repo(repo: str) -> str:
    value = repo.strip()
    if not REPO_RE.fullmatch(value):
        raise ReportError(f"invalid GitHub repository: {repo!r}; expected owner/name")
    owner, name = value.split("/", 1)
    if owner in (".", "..") or name in (".", ".."):
        raise ReportError(f"invalid GitHub repository: {repo!r}; expected owner/name")
    return value


def resolve_repo(explicit: str | None = None) -> str:
    """Resolve the report destination from CLI, environment or git remote."""

    if explicit:
        return validate_repo(explicit)
    configured = os.environ.get(REPO_ENV) or os.environ.get("KAOS_GITHUB_REPO")
    if configured:
        return validate_repo(configured)
    if command_available("git"):
        result = safe_command(["git", "remote", "get-url", "origin"])
        remote = result.get("output", "")
        if result.get("ok") and remote:
            candidate = parse_github_remote(remote)
            if candidate:
                return validate_repo(candidate)
    return DEFAULT_REPO


def parse_github_remote(remote: str) -> str | None:
    value = remote.strip().removesuffix(".git")
    scp = re.match(r"^[^@\s]+@github\.com:(.+)$", value)
    if scp:
        path = scp.group(1)
    else:
        parsed = urllib.parse.urlparse(value)
        if parsed.hostname not in ("github.com", "www.github.com"):
            return None
        path = parsed.path
    segments = [segment for segment in path.split("/") if segment]
    if len(segments) < 2:
        return None
    return f"{segments[-2]}/{segments[-1]}"


def validate_issues_dir(value: str) -> str:
    cleaned = value.strip().replace("\\", "/").strip("/")
    segments = cleaned.split("/") if cleaned else []
    if not segments or any(not SEGMENT_RE.fullmatch(segment) for segment in segments):
        raise ReportError(f"invalid issues directory: {value!r}")
    if any(segment in (".", "..") for segment in segments):
        raise ReportError(f"invalid issues directory: {value!r}")
    return cleaned


def github_report_path(issues_dir: str, filename: str, generated_at: str) -> str:
    directory = validate_issues_dir(issues_dir)
    date = generated_at[:10]
    if (
        not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date)
        or not SEGMENT_RE.fullmatch(filename)
        or filename in (".", "..")
    ):
        raise ReportError("invalid report path components")
    return f"{directory}/{date}/{filename}"


def upload_report(
    report: dict[str, Any],
    repo: str,
    path: str,
    branch: str,
    token: str,
    message: str | None = None,
) -> dict[str, Any]:
    """Create the report file in the repository through the GitHub Contents API."""

    if not token.strip():
        raise ReportError(
            f"{TOKEN_ENV} is required for upload; set it in the environment and never pass it on the command line"
        )
    validate_repo(repo)
    directory, separator, filename = path.rpartition("/")
    if (
        not separator
        or not SEGMENT_RE.fullmatch(filename)
        or filename in (".", "..")
    ):
        raise ReportError(f"invalid report path: {path!r}")
    validate_issues_dir(directory)
    if not re.fullmatch(r"[\w.-]+", branch) or branch in (".", ".."):
        raise ReportError(f"invalid branch: {branch!r}")

    content = json.dumps(report, indent=2, sort_keys=True).encode("utf-8")
    payload = json.dumps(
        {
            "message": (
                message or f"Add KAOS log report {report.get('generated_at', '')}"
            ).strip(),
            "content": base64.b64encode(content).decode("ascii"),
            "branch": branch,
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/contents/{path}",
        data=payload,
        method="PUT",
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token.strip()}",
            "Content-Type": "application/json",
            "User-Agent": "kaos-cli",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as error:
        raw = error.read()
        try:
            detail = json.loads(raw).get("message", "")
        except (json.JSONDecodeError, AttributeError):
            detail = raw.decode(errors="ignore")[:500]
        detail = redact_text(detail)
        raise ReportError(
            f"GitHub upload failed (HTTP {error.code}): {detail or error.reason}"
        ) from error
    except (OSError, ValueError) as error:
        raise ReportError(f"GitHub upload failed: {redact_text(str(error))}") from error
