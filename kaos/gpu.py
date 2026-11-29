"""Shared GPU detection helpers for the Platform API and KAOS doctor.

ROCm 10.2 moved the version file from ``/opt/rocm/.info/version`` to
``/opt/rocm/core-<version>/.info/version``, so detection must consult both
layouts and the signed package metadata before falling back.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Callable

CommandRunner = Callable[[list[str]], str]

VERSION_FILES = ("/opt/rocm/.info/version", "/opt/rocm/version")
ROCM_PACKAGES = (
    "amdrocm-core10.2-gfx1200",
    "amdrocm10.2-gfx1200",
    "amdrocm-runtime10.2",
    "rocm-core",
)
VERSION_RE = re.compile(r"\b\d+\.\d+\.\d+\b")
ARCH_RE = re.compile(r"gfx[0-9a-fA-F]+")


def _run_cmd(args: list[str]) -> str:
    if not shutil.which(args[0]):
        return ""
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=5, check=False)
    except (OSError, subprocess.SubprocessError):
        return ""
    return "\n".join(part for part in (result.stdout, result.stderr) if part)


def _version_from_text(text: str) -> str:
    match = VERSION_RE.search(text)
    return match.group(0) if match else ""


def _version_key(value: str) -> tuple[int, ...]:
    try:
        return tuple(int(part) for part in value.split("."))
    except ValueError:
        return (0,)


def detect_rocm_version(run_cmd: CommandRunner | None = None) -> str:
    """Return the ROCm release, preferring an explicit environment override.

    Sources, in order: ``KAOS_ROCM_VERSION``, version files in either ROCm
    layout, then the installed signed package version. The highest version
    found is returned when multiple core layouts are present.
    """
    override = os.environ.get("KAOS_ROCM_VERSION", "").strip()
    if override:
        return override

    runner = run_cmd or _run_cmd
    candidates = list(VERSION_FILES)
    rocm_root = Path("/opt/rocm")
    if rocm_root.is_dir():
        candidates.extend(str(path) for path in rocm_root.glob("core-*/.info/version"))

    found: list[str] = []
    for candidate in candidates:
        path = Path(candidate)
        if path.is_file():
            version = _version_from_text(path.read_text(errors="ignore"))
            if version:
                found.append(version)

    package_version = _version_from_text(
        runner(["dpkg-query", "-W", "-f=${Version}\\n", *ROCM_PACKAGES])
    )
    if package_version:
        found.append(package_version)

    return max(found, key=_version_key) if found else ""


def detect_gpu_arch(run_cmd: CommandRunner | None = None) -> str:
    """Return the first GPU architecture reported by ``rocminfo``."""
    runner = run_cmd or _run_cmd
    if not shutil.which("rocminfo"):
        return ""
    match = ARCH_RE.search(runner(["rocminfo"]))
    return match.group(0) if match else ""
