#!/usr/bin/env python3
"""Offline validation for KAOS specs, ADRs, licences and Python sources.

Designed to be the single check used by local developers and CI.
Requires PyYAML only for the OpenAPI check.
"""

from __future__ import annotations

import argparse
import configparser
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

ADR_RE = re.compile(r"\|\s*\[([^\]]+)\]\(([^)]+)\)\s*\|")


class Check:
    def __init__(self, name: str) -> None:
        self.name = name
        self.errors: list[str] = []
        self.skipped: list[str] = []

    def error(self, message: str) -> None:
        self.errors.append(message)

    def skip(self, message: str) -> None:
        self.skipped.append(message)

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "ok": not self.errors,
            "errors": self.errors,
            "skipped": self.skipped,
        }


def check_openapi(root: Path = ROOT) -> Check:
    result = Check("openapi")
    path = root / "docs" / "api" / "openapi.yaml"
    if not path.exists():
        result.error(f"missing {path}")
        return result
    try:
        import yaml
    except ImportError:
        result.skip("PyYAML not installed; skipping OpenAPI parse")
        return result
    try:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception as error:
        result.error(f"invalid YAML: {error}")
        return result

    if document.get("openapi") != "3.1.0":
        result.error(f"expected openapi 3.1.0, got {document.get('openapi')!r}")
    paths = document.get("paths") or {}
    if len(paths) < 8:
        result.error(f"expected at least 8 paths, found {len(paths)}")
    for path_name, operations in paths.items():
        if not isinstance(operations, dict):
            result.error(f"{path_name}: path item is not an object")
            continue
        for method, operation in operations.items():
            if method not in ("get", "post", "put", "patch", "delete"):
                continue
            if not isinstance(operation, dict):
                result.error(f"{method.upper()} {path_name}: operation is not an object")
                continue
            if not operation.get("operationId"):
                result.error(f"{method.upper()} {path_name}: missing operationId")
            if not operation.get("responses"):
                result.error(f"{method.upper()} {path_name}: missing responses")
    if not document.get("components", {}).get("schemas"):
        result.error("no reusable schemas in components.schemas")
    return result


def check_adr_index(root: Path = ROOT) -> Check:
    result = Check("adr-index")
    adr_dir = root / "docs" / "adr"
    index = adr_dir / "README.md"
    if not index.exists():
        result.error(f"missing {index}")
        return result

    text = index.read_text(encoding="utf-8")
    linked: dict[str, str] = {}
    for title, target in ADR_RE.findall(text):
        if target.endswith(".md"):
            linked[target] = title

    files = sorted(adr_dir.glob("[0-9][0-9][0-9][0-9]-*.md"))
    if not files:
        result.error("no ADR files found")
    for path in files:
        if path.name not in linked:
            result.error(f"{path.name} is not listed in docs/adr/README.md")
        content = path.read_text(encoding="utf-8")
        if "Status:" not in content or "Decision" not in content:
            result.error(f"{path.name} is missing Status or Decision section")
    for target in linked:
        if not (adr_dir / target).exists():
            result.error(f"docs/adr/README.md links to missing {target}")
    return result


def check_licences(root: Path = ROOT) -> Check:
    result = Check("licences")
    sys.path.insert(0, str(root))
    try:
        from kaos.desktop.licensing import validate as validate_licences
    except ImportError as error:
        result.error(f"cannot import licence gate: {error}")
        return result
    issues, _ = validate_licences(root / "docs" / "desktop" / "licenses.json")
    result.errors.extend(issues)
    return result


def check_desktop_manifest(root: Path = ROOT) -> Check:
    result = Check("desktop-manifest")
    sys.path.insert(0, str(root))
    try:
        from kaos.desktop.packaging import validate as validate_packages
    except ImportError as error:
        result.error(f"cannot import package gate: {error}")
        return result
    desktop = root / "docs" / "desktop"
    issues, _ = validate_packages(
        desktop / "packages.json", desktop / "licenses.json"
    )
    result.errors.extend(issues)
    return result


def check_common_baseline(root: Path = ROOT) -> Check:
    result = Check("common-baseline")
    sys.path.insert(0, str(root))
    try:
        from kaos.packaging.baseline import (
            validate as validate_baseline,
            validate_stable_plan_coverage,
        )
    except ImportError as error:
        result.error(f"cannot import common baseline gate: {error}")
        return result
    desktop = root / "docs" / "desktop"
    baseline_path = root / "docs" / "packaging" / "common-baseline.json"
    issues, _ = validate_baseline(
        baseline_path,
        desktop / "packages.json",
        desktop / "licenses.json",
    )
    result.errors.extend(issues)
    result.errors.extend(
        validate_stable_plan_coverage(
            baseline_path, root / "docs" / "release" / "stable-v1-plan.json"
        )
    )
    return result


def check_stable_plan(root: Path = ROOT) -> Check:
    result = Check("stable-plan")
    sys.path.insert(0, str(root))
    try:
        from kaos.packaging.stable_plan import validate as validate_stable_plan
    except ImportError as error:
        result.error(f"cannot import stable plan gate: {error}")
        return result
    issues, _ = validate_stable_plan(root / "docs" / "release" / "stable-v1-plan.json")
    result.errors.extend(issues)
    return result


def check_first_boot_inventory(root: Path = ROOT) -> Check:
    result = Check("first-boot-inventory")
    sys.path.insert(0, str(root))
    try:
        from kaos.packaging.first_boot import validate as validate_first_boot
    except ImportError as error:
        result.error(f"cannot import first-boot inventory gate: {error}")
        return result
    issues, _ = validate_first_boot(
        root / "docs" / "native" / "first-boot-services.json",
        root / "docs" / "release" / "stable-v1-plan.json",
    )
    result.errors.extend(issues)
    return result


def check_plane_coverage(root: Path = ROOT) -> Check:
    result = Check("plane-coverage")
    sys.path.insert(0, str(root))
    try:
        from kaos.packaging.plane_coverage import validate as validate_plane_coverage
    except ImportError as error:
        result.error(f"cannot import plane coverage gate: {error}")
        return result
    result.errors.extend(
        validate_plane_coverage(
            root / "docs" / "release" / "stable-v1-plan.json",
            root / "docs" / "packaging" / "common-baseline.json",
            root / "docs" / "native" / "first-boot-services.json",
        )
    )
    return result


def check_validation_matrix(root: Path = ROOT) -> Check:
    result = Check("validation-matrix")
    from tools.ci.validation_matrix import validate_file as validate_matrix

    result.errors.extend(validate_matrix(root / "docs" / "validation" / "matrix.json"))
    return result


def check_support_policy(root: Path = ROOT) -> Check:
    result = Check("support-policy")
    from tools.ci.support_policy import validate_file as validate_policy

    result.errors.extend(validate_policy(root / "docs" / "support" / "policy.json"))
    return result


def check_release_gate(root: Path = ROOT) -> Check:
    result = Check("release-gate")
    from tools.ci.release_gate import validate_file as validate_release_gate

    # CI verifies signed local artifacts separately when they are present;
    # a clean checkout cannot be expected to contain the local-only files.
    result.errors.extend(
        validate_release_gate(root=root, require_local_artifacts=False)
    )
    return result


def check_externals(root: Path = ROOT) -> Check:
    result = Check("externals")
    directory = root / "externals"
    if not directory.exists() or not (directory / "SHA256SUMS").exists():
        result.skip("no downloaded externals to verify")
        return result
    from tools.ci.verify_externals import verify as verify_external_files

    report = verify_external_files(directory)
    if not report["files"]:
        result.skip("no known image files in externals/")
        return result
    for name, item in report["files"].items():
        if not item["ok"]:
            result.error(f"{name}: {item.get('error', 'checksum mismatch')}")
    return result


def check_python_sources(root: Path = ROOT) -> Check:
    result = Check("python-syntax")
    for directory in ("kaos", "tools", "tests"):
        for path in (root / directory).rglob("*.py"):
            try:
                compile(path.read_text(encoding="utf-8"), str(path), "exec")
            except (SyntaxError, UnicodeError) as error:
                result.error(f"{path.relative_to(root)}: {error}")
    return result


def bash_script_path(path: Path) -> str:
    """Return a path usable by bash, translating Windows drives for WSL."""
    resolved = path.resolve()
    if os.name != "nt":
        return resolved.as_posix()

    drive, tail = os.path.splitdrive(str(resolved))
    if not drive:
        return resolved.as_posix()
    letter = drive.rstrip(":\\/").lower()
    return f"/mnt/{letter}/{tail.replace(os.sep, '/')}"


def check_shell_scripts(root: Path = ROOT) -> Check:
    result = Check("shell-syntax")
    scripts = (
        list((root / "tools" / "build").glob("*.sh"))
        + list((root / "tools" / "build" / "config").glob("*.sh"))
        + list((root / "tools" / "packaging").glob("*.sh"))
        + list((root / "tools" / "ai").glob("*.sh"))
        + list((root / "tools" / "desktop").glob("*.sh"))
        + list((root / "tools" / "desktop" / "bin").glob("*"))
        + list((root / "tools" / "connect").glob("*.sh"))
        + list((root / "tools" / "firstboot").glob("*.sh"))
    )
    if not scripts:
        result.error("no shell scripts found")
        return result
    try:
        probe = subprocess.run(
            ["bash", "--version"], capture_output=True, text=True, check=False
        )
        if probe.returncode != 0 or "GNU bash" not in (probe.stdout + probe.stderr):
            result.skip("bash is not usable here; skipping shell syntax check")
            return result
        for path in scripts:
            completed = subprocess.run(
                ["bash", "-n", bash_script_path(path)],
                capture_output=True,
                text=True,
                check=False,
            )
            if completed.returncode != 0:
                result.error(
                    f"{path.relative_to(root)}: "
                    f"{(completed.stderr or completed.stdout).strip()}"
                )
    except FileNotFoundError:
        result.skip("bash not installed; skipping shell syntax check")
    return result


def check_wsl_config(root: Path = ROOT) -> Check:
    result = Check("wsl-config")
    config_dir = root / "tools" / "build" / "config"
    profile_path = config_dir / "kaos-terminal-profile.json"
    conf_path = config_dir / "wsl-distribution.conf"

    for path in (profile_path, conf_path):
        if not path.is_file():
            result.error(f"missing {path.relative_to(root)}")
    if result.errors:
        return result

    try:
        profile = json.loads(profile_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeError) as error:
        result.error(f"kaos-terminal-profile.json: invalid JSON: {error}")
        profile = None

    if isinstance(profile, dict):
        if not isinstance(profile.get("profiles"), list):
            result.error("terminal profile 'profiles' must be an array")
        if not isinstance(profile.get("schemes"), list):
            result.error("terminal profile 'schemes' must be an array")

    parser = configparser.ConfigParser()
    try:
        parser.read_string(conf_path.read_text(encoding="utf-8"))
    except (configparser.Error, UnicodeError) as error:
        result.error(f"wsl-distribution.conf: {error}")

    required = {
        "oobe": ("command", "defaultuid", "defaultname"),
        "shortcut": ("enabled", "icon"),
        "windowsterminal": ("enabled", "profiletemplate"),
    }
    for section, keys in required.items():
        if not parser.has_section(section):
            result.error(f"wsl-distribution.conf: missing [{section}]")
            continue
        for key in keys:
            if not parser.has_option(section, key):
                result.error(f"wsl-distribution.conf: missing {section}.{key}")
    return result


def check_desktop_accessibility(root: Path = ROOT) -> Check:
    result = Check("desktop-a11y")
    source = root / "tools" / "desktop" / "kaos-session" / "main.cpp"
    if not source.is_file():
        result.error(f"missing {source.relative_to(root)}")
        return result
    text = source.read_text(encoding="utf-8")
    for marker in (
        "setAccessibleName",
        "setAccessibleDescription",
        "QShortcut",
        "QKeySequence::Quit",
        "i18n(",
    ):
        if marker not in text:
            result.error(f"kaos-session is missing accessibility/i18n marker: {marker}")
    translation = root / "tools" / "desktop" / "kaos-session" / "po" / "de.po"
    if not translation.is_file():
        result.error("missing German translation catalogue for kaos-session")
    elif "msgstr" not in translation.read_text(encoding="utf-8"):
        result.error("German translation catalogue has no translations")
    return result


def check_desktop_session_actions(root: Path = ROOT) -> Check:
    result = Check("desktop-session-actions")
    session = root / "tools" / "desktop" / "kaos-session"
    sources = {
        "main.cpp": session / "main.cpp",
        "CMakeLists.txt": session / "CMakeLists.txt",
        "build-desktop.sh": root / "tools" / "desktop" / "build-desktop.sh",
    }
    texts: dict[str, str] = {}
    for name, path in sources.items():
        if not path.is_file():
            result.error(f"missing {path.relative_to(root)}")
        else:
            texts[name] = path.read_text(encoding="utf-8")
    if result.errors:
        return result

    for marker in (
        "QDBusConnection::systemBus",
        "callWithArgumentList",
        "org.freedesktop.login1.Manager",
        '"Lock"',
        '"TerminateSession"',
        '"Reboot"',
        '"PowerOff"',
        "--print-session-actions",
    ):
        if marker not in texts["main.cpp"]:
            result.error(f"kaos-session is missing logind action marker: {marker}")
    if "Qt6::DBus" not in texts["CMakeLists.txt"]:
        result.error("kaos-session CMake target does not link Qt6::DBus")
    if "libqt6dbus6" not in texts["build-desktop.sh"]:
        result.error("kaos-session package does not declare libqt6dbus6")
    return result


def check_ai_build(root: Path = ROOT) -> Check:
    result = Check("ai-build")
    script = root / "tools" / "ai" / "build-llama.sh"
    readme = root / "tools" / "ai" / "README.md"
    for path in (script, readme):
        if not path.is_file():
            result.error(f"missing {path.relative_to(root)}")
    if result.errors:
        return result
    text = script.read_text(encoding="utf-8")
    pin = "b80ec40d090c71399d9eb42eed17f4575ddef97c"
    if pin not in text:
        result.error(f"build-llama.sh does not pin llama.cpp commit {pin}")
    return result


def check_local_artifacts(root: Path = ROOT) -> Check:
    result = Check("local-artifacts")
    from tools.ci.local_artifacts import inspect

    issues, skipped = inspect(root=root)
    result.errors.extend(issues)
    result.skipped.extend(skipped)
    return result


def check_pages_workflow(root: Path = ROOT) -> Check:
    result = Check("pages-workflow")
    path = root / ".github" / "workflows" / "jekyll-gh-pages.yml"
    if not path.is_file():
        result.error("missing .github/workflows/jekyll-gh-pages.yml")
        return result
    try:
        import yaml
    except ImportError:
        result.skip("PyYAML not installed; skipping Pages workflow parse")
        return result
    from tools.ci.pages_workflow import validate_file, validate_workflow_set

    result.errors.extend(validate_file(path))
    result.errors.extend(validate_workflow_set(root))
    return result


def check_test_stages(root: Path = ROOT) -> Check:
    result = Check("test-stages")
    sys.path.insert(0, str(root))
    from tools.test.run import validate_stages

    result.errors.extend(validate_stages(root))
    return result


def run_all(root: Path = ROOT) -> list[Check]:
    return [
        check_openapi(root),
        check_adr_index(root),
        check_licences(root),
        check_desktop_manifest(root),
        check_common_baseline(root),
        check_stable_plan(root),
        check_first_boot_inventory(root),
        check_plane_coverage(root),
        check_validation_matrix(root),
        check_support_policy(root),
        check_release_gate(root),
        check_externals(root),
        check_python_sources(root),
        check_shell_scripts(root),
        check_wsl_config(root),
        check_desktop_accessibility(root),
        check_desktop_session_actions(root),
        check_ai_build(root),
        check_local_artifacts(root),
        check_pages_workflow(root),
        check_test_stages(root),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate KAOS specs and sources")
    parser.add_argument("--json", action="store_true", help="emit JSON results")
    args = parser.parse_args(argv)

    checks = run_all()
    if args.json:
        print(json.dumps([check.as_dict() for check in checks], indent=2))
    else:
        for check in checks:
            state = "OK" if not check.errors else "FAIL"
            print(f"[{state}] {check.name}")
            for error in check.errors:
                print(f"    {error}")
            for skipped in check.skipped:
                print(f"    SKIP: {skipped}")
    return 1 if any(check.errors for check in checks) else 0


if __name__ == "__main__":
    raise SystemExit(main())
