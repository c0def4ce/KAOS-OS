#!/usr/bin/env python3
"""Run the KAOS test stages, record redacted results and upload them.

    py tools/test/run.py                    run every stage, then upload
    py tools/test/run.py --list             list stages and labels
    py tools/test/run.py --stages static,unit --local-only

Stages are defined in docs/testing/stages.json. Light stages run concurrently;
boot stages run one at a time. Results are written to dist/test-results/ and,
unless --local-only is given, uploaded to test-results/YYYY-MM-DD/ in the
GitHub repository through the same Contents API path as diagnostic reports.
"""

from __future__ import annotations

import argparse
import concurrent.futures as futures
import datetime as dt
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kaos.core import log_report  # noqa: E402
from kaos.platform import detect_adapter  # noqa: E402
from tools.ci.validate import bash_script_path  # noqa: E402

STAGES_PATH = ROOT / "docs" / "testing" / "stages.json"
RELEASE_PATH = ROOT / "docs" / "release" / "test-stage.json"
SCHEMA = "kaos-test-results/1"
RESULTS_DIRECTORY = "test-results"
RESULTS_DIR_ENV = "KAOS_TEST_RESULTS_DIR"
DISTRO_ENV = "KAOS_TEST_WSL_DISTRO"
STAGE_ID_RE = re.compile(r"^[a-z][a-z0-9-]*$")
VALID_KINDS = ("command", "unittest", "export", "boot")
VALID_LANES = ("light", "boot")
OUTPUT_TAIL_CHARS = 2000

EXIT_PASSED = 0
EXIT_FAILED = 1
EXIT_NOT_UPLOADED = 2
EXIT_UPLOAD_FAILED = 3


def load_stages(path: Path = STAGES_PATH) -> dict[str, Any]:
    document = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict) or not isinstance(document.get("stages"), list):
        raise ValueError("stages.json must contain a stages array")
    return document


def validate_stages(root: Path = ROOT) -> list[str]:
    """Check the stage definitions and the public test-stage release record."""

    issues: list[str] = []
    try:
        document = load_stages(root / "docs" / "testing" / "stages.json")
    except (OSError, ValueError) as error:
        return [f"cannot read stages.json: {error}"]

    if str(document.get("version", "")) != "1.0":
        issues.append("stages.json version must be '1.0'")
    if not str(document.get("release", "")).strip():
        issues.append("stages.json release is required")

    seen_ids: set[str] = set()
    seen_labels: set[str] = set()
    for index, stage in enumerate(document["stages"]):
        label = f"stages[{index}]"
        if not isinstance(stage, dict):
            issues.append(f"{label} must be an object")
            continue
        stage_id = str(stage.get("id", ""))
        if not STAGE_ID_RE.fullmatch(stage_id) or stage_id in seen_ids:
            issues.append(f"{label}: missing, invalid or duplicate id {stage_id!r}")
        seen_ids.add(stage_id)
        stage_label = str(stage.get("label", ""))
        if not stage_label or stage_label in seen_labels:
            issues.append(f"{stage_id}: missing or duplicate label {stage_label!r}")
        seen_labels.add(stage_label)
        if not str(stage.get("title", "")).strip():
            issues.append(f"{stage_id}: title is required")
        if stage.get("kind") not in VALID_KINDS:
            issues.append(f"{stage_id}: invalid kind {stage.get('kind')!r}")
        if stage.get("lane") not in VALID_LANES:
            issues.append(f"{stage_id}: invalid lane {stage.get('lane')!r}")
        timeout = stage.get("timeout")
        if not isinstance(timeout, int) or isinstance(timeout, bool) or timeout <= 0:
            issues.append(f"{stage_id}: timeout must be a positive integer")

        kind = stage.get("kind")
        if kind == "command":
            command = stage.get("command")
            if not isinstance(command, list) or not command:
                issues.append(f"{stage_id}: command must be a non-empty array")
            else:
                for part in command:
                    if isinstance(part, str) and part.startswith(("tools/", "tests/", "docs/")):
                        if not (root / part).is_file():
                            issues.append(f"{stage_id}: missing {part}")
        if kind == "boot":
            if stage.get("lane") != "boot":
                issues.append(f"{stage_id}: boot stages must use lane 'boot'")
            script = str(stage.get("script", ""))
            if not (root / script).is_file():
                issues.append(f"{stage_id}: missing script {script or '(unset)'}")
            if not str(stage.get("image", "")).startswith("dist/"):
                issues.append(f"{stage_id}: boot image must be a local dist/ path")

    release_stages = None
    try:
        release_path = root / "docs" / "release" / "test-stage.json"
        release = json.loads(release_path.read_text(encoding="utf-8"))
        release_stages = release.get("stages")
        if release.get("release") != document.get("release"):
            issues.append("docs/release/test-stage.json release does not match stages.json")
        if release.get("release_ready") is not False or release.get("public") is not False:
            issues.append("test-stage release must stay non-public and not release_ready")
        expected = [
            {"id": stage["id"], "label": stage["label"], "title": stage["title"]}
            for stage in document["stages"]
            if isinstance(stage, dict) and {"id", "label", "title"} <= stage.keys()
        ]
        if release_stages != expected:
            issues.append("docs/release/test-stage.json stages do not match stages.json")
    except (OSError, ValueError) as error:
        issues.append(f"cannot read docs/release/test-stage.json: {error}")
    return issues


def select_stages(document: dict[str, Any], wanted: list[str] | None) -> list[dict[str, Any]]:
    stages = list(document["stages"])
    if not wanted:
        return stages
    known = {stage["id"] for stage in stages}
    unknown = [item for item in wanted if item not in known]
    if unknown:
        raise ValueError(f"unknown stage(s): {', '.join(unknown)}")
    return [stage for stage in stages if stage["id"] in wanted]


def resolve_argv(command: list[str]) -> list[str]:
    return [sys.executable if part == "{python}" else part for part in command]


def run_process(argv: list[str], cwd: Path, timeout: int) -> tuple[int, str]:
    try:
        completed = subprocess.run(
            argv,
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {timeout}s"
    except OSError as error:
        return 127, str(error)
    return completed.returncode, (completed.stdout or "") + (completed.stderr or "")


def boot_argv(stage: dict[str, Any], root: Path) -> list[str]:
    script = bash_script_path(root / stage["script"])
    image = bash_script_path(root / stage["image"])
    if os.name == "nt":
        return ["wsl", "-d", os.environ.get(DISTRO_ENV, ""), "--", "bash", script, image]
    return ["bash", script, image]


def prerequisite_skip(stage: dict[str, Any], root: Path) -> str:
    """Return a reason to skip the stage on this host, or an empty string."""

    if stage["kind"] == "export" and not (root / ".git").exists():
        return "not a git checkout; the export stage needs committed HEAD"
    if stage["kind"] == "boot":
        if not (root / stage["image"]).is_file():
            return f"local image absent: {stage['image']}"
        if os.name == "nt":
            if not os.environ.get(DISTRO_ENV, "").strip():
                return f"set {DISTRO_ENV} to a WSL distribution that has qemu-system-x86_64"
            if shutil.which("wsl") is None:
                return "wsl.exe is not available on this host"
        elif shutil.which("bash") is None:
            return "bash is not available on this host"
    return ""


def run_export(stage: dict[str, Any], root: Path) -> tuple[int, str]:
    archive = subprocess.run(
        ["git", "archive", "--format=tar", "HEAD"],
        cwd=root,
        capture_output=True,
        check=False,
    )
    if archive.returncode != 0:
        return archive.returncode, archive.stderr.decode("utf-8", errors="replace")
    outputs: list[str] = []
    with tempfile.TemporaryDirectory(prefix="kaos-export-") as directory:
        with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tree:
            tree.extractall(directory, filter="data")
        steps = (
            ("validate", ["{python}", "tools/ci/validate.py"]),
            ("unit", ["{python}", "-m", "unittest", "discover", "-s", "tests", "-q"]),
        )
        for name, command in steps:
            code, output = run_process(
                resolve_argv(command), Path(directory), stage["timeout"]
            )
            outputs.append(f"== {name} ==\n{output}")
            if code != 0:
                return code, "\n".join(outputs)
    return 0, "\n".join(outputs)


def run_stage(stage: dict[str, Any], root: Path = ROOT) -> dict[str, Any]:
    result: dict[str, Any] = {
        "id": stage["id"],
        "label": stage["label"],
        "title": stage["title"],
        "lane": stage["lane"],
        "status": "pass",
        "duration_s": 0.0,
        "reason": "",
        "output_tail": "",
    }
    started = time.monotonic()
    reason = prerequisite_skip(stage, root)
    if reason:
        result.update(status="skip", reason=reason)
    else:
        kind = stage["kind"]
        if kind == "export":
            code, output = run_export(stage, root)
        elif kind == "unittest":
            code, output = run_process(
                resolve_argv(["{python}", "-m", "unittest", "discover", "-s", "tests", "-q"]),
                root,
                stage["timeout"],
            )
        elif kind == "boot":
            code, output = run_process(boot_argv(stage, root), root, stage["timeout"])
        else:
            code, output = run_process(resolve_argv(stage["command"]), root, stage["timeout"])
        result["status"] = "pass" if code == 0 else "fail"
        if code != 0:
            result["reason"] = f"exit code {code}"
        result["output_tail"] = log_report.redact_text(output)[-OUTPUT_TAIL_CHARS:]
    result["duration_s"] = round(time.monotonic() - started, 1)
    return result


def run_stages(stages: list[dict[str, Any]], root: Path = ROOT) -> list[dict[str, Any]]:
    light = [stage for stage in stages if stage["lane"] == "light"]
    boot = [stage for stage in stages if stage["lane"] == "boot"]
    results: dict[str, dict[str, Any]] = {}

    def boot_lane() -> None:
        for stage in boot:
            results[stage["id"]] = run_stage(stage, root)

    with futures.ThreadPoolExecutor(max_workers=len(light) + 1) as pool:
        lane = pool.submit(boot_lane)
        pending = {pool.submit(run_stage, stage, root): stage["id"] for stage in light}
        for future in futures.as_completed(pending):
            results[pending[future]] = future.result()
        lane.result()
    return [results[stage["id"]] for stage in stages]


def git_state(root: Path) -> tuple[str, bool]:
    """Return (HEAD sha, has-uncommitted-changes) for the repository at root."""

    def git(*args: str) -> subprocess.CompletedProcess[str] | None:
        try:
            return subprocess.run(
                ["git", *args], cwd=root, capture_output=True, text=True,
                timeout=20, check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return None

    head = git("rev-parse", "HEAD")
    status = git("status", "--porcelain")
    commit = head.stdout.strip() if head and head.returncode == 0 else ""
    dirty = bool(status.stdout.strip()) if status and status.returncode == 0 else True
    return commit, dirty


def build_report(
    results: list[dict[str, Any]],
    release: str,
    started: dt.datetime,
    commit: str,
    dirty: bool,
) -> dict[str, Any]:
    finished = dt.datetime.now(dt.timezone.utc)
    counts = {"pass": 0, "fail": 0, "skip": 0}
    for result in results:
        counts[result["status"]] += 1
    if counts["fail"]:
        overall = "fail"
    elif counts["skip"]:
        overall = "pass-with-skips"
    else:
        overall = "pass"
    short = commit[:7] if commit else "nogit"
    run_id = f"{started.strftime('%Y%m%dT%H%M%SZ')}-{short}"
    report = {
        "schema": SCHEMA,
        "release": release,
        "run_id": run_id,
        "generated_at": started.isoformat(timespec="seconds"),
        "finished_at": finished.isoformat(timespec="seconds"),
        "duration_s": round((finished - started).total_seconds(), 1),
        "commit": commit,
        "dirty": dirty,
        "host": {
            "os": platform.system(),
            "release": platform.release(),
            "python": platform.python_version(),
            "adapter": detect_adapter(),
        },
        "overall": overall,
        "summary": counts,
        "stages": results,
    }
    return log_report.redact_data(report)


def write_results(report: dict[str, Any], directory: Path) -> Path:
    destination = directory / f"kaos-test-{report['run_id']}.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return destination


def results_directory() -> Path:
    configured = os.environ.get(RESULTS_DIR_ENV, "").strip()
    return Path(configured).expanduser() if configured else ROOT / "dist" / "test-results"


def exit_code_for(report: dict[str, Any]) -> int:
    return EXIT_FAILED if report["overall"] == "fail" else EXIT_PASSED


def print_summary(report: dict[str, Any], destination: Path) -> None:
    print(f"KAOS test stage {report['release']} - run {report['run_id']}")
    for result in report["stages"]:
        mark = {"pass": "PASS", "fail": "FAIL", "skip": "SKIP"}[result["status"]]
        detail = f" ({result['reason']})" if result["reason"] else ""
        print(f"[{mark}] {result['label']}: {result['title']} [{result['duration_s']}s]{detail}")
    print(f"Overall: {report['overall']}  ({report['duration_s']}s wall time)")
    print(f"Results: {destination}")


def resolve_token() -> str:
    """Return KAOS_GITHUB_TOKEN from this process or, on Windows, the user scope."""

    token = os.environ.get(log_report.TOKEN_ENV, "").strip()
    if token or os.name != "nt":
        return token
    try:
        import winreg
    except ImportError:
        return ""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
            value, _ = winreg.QueryValueEx(key, log_report.TOKEN_ENV)
    except OSError:
        return ""
    return str(value).strip()


def upload(report: dict[str, Any], repo: str | None, branch: str) -> tuple[int, str]:
    token = resolve_token()
    if not token:
        return EXIT_NOT_UPLOADED, (
            f"Upload not done: set {log_report.TOKEN_ENV} or pass --local-only. "
            "The results file was kept locally."
        )
    try:
        target = log_report.resolve_repo(repo)
        path = log_report.github_report_path(
            RESULTS_DIRECTORY, f"kaos-test-{report['run_id']}.json", report["generated_at"]
        )
        result = log_report.upload_report(
            report,
            target,
            path,
            branch,
            token,
            message=f"Add KAOS test results {report['run_id']}",
        )
    except log_report.ReportError as error:
        return EXIT_UPLOAD_FAILED, f"Upload failed: {log_report.redact_text(str(error))}"
    content = result.get("content") or {}
    url = log_report.redact_text(str(content.get("html_url") or f"{target}@{path}"))
    return EXIT_PASSED, f"Uploaded: {url}"


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run KAOS test stages and upload results")
    parser.add_argument("--stages", help="comma-separated stage ids (default: all)")
    parser.add_argument("--list", action="store_true", help="list the stages and exit")
    parser.add_argument(
        "--local-only", action="store_true", help="keep results on this host; do not upload"
    )
    parser.add_argument("--repo", help="owner/name override for the results repository")
    parser.add_argument("--branch", default=log_report.DEFAULT_BRANCH, help="upload branch")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    document = load_stages()
    if args.list:
        for stage in document["stages"]:
            print(f"{stage['label']:<22} {stage['lane']:<6} {stage['id']:<14} {stage['title']}")
        return EXIT_PASSED

    issues = validate_stages()
    if issues:
        for issue in issues:
            print(f"ERROR: {issue}")
        return EXIT_FAILED

    wanted = [item.strip() for item in args.stages.split(",")] if args.stages else None
    try:
        stages = select_stages(document, wanted)
    except ValueError as error:
        print(f"ERROR: {error}")
        return EXIT_FAILED

    started = dt.datetime.now(dt.timezone.utc)
    commit, dirty = git_state(ROOT)
    results = run_stages(stages, ROOT)
    report = build_report(results, document["release"], started, commit, dirty)
    destination = write_results(report, results_directory())
    print_summary(report, destination)

    if args.local_only:
        return exit_code_for(report)
    upload_code, message = upload(report, args.repo, args.branch)
    print(message)
    if upload_code != EXIT_PASSED:
        return upload_code
    return exit_code_for(report)


if __name__ == "__main__":
    raise SystemExit(main())
