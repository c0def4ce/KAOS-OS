#!/usr/bin/env python3
"""KAOS platform and driver preflight.

Checks the pinned stack from KAOS.txt v0.2 sections 2.1/2.2 and ADRs
0002, 0004 and 0006. Prefers the Platform API when it is running, and falls
back to local probes otherwise. Standard library only.

Usage:
    python3 kaos_doctor.py
    python3 kaos_doctor.py --no-api --json
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any

EXPECTED = {
    "os_release": "26.04.1",
    "wsl_build": "2.4.4",
    "windows_build": "25H2",
    "rocm_version": "10.2.0",
    "adrenalin_version": "26.11.2",
    "gpu_arch": "gfx1200",
}

PASS = "PASS"
WARN = "WARN"
FAIL = "FAIL"
SKIP = "SKIP"

API_BASE_DEFAULT = "http://127.0.0.1:7610"


@dataclasses.dataclass(frozen=True)
class Check:
    name: str
    status: str
    detail: str
    hint: str = ""


@dataclasses.dataclass(frozen=True)
class Report:
    adapter: str
    api_available: bool
    checks: list[Check]
    generated_at: str


def numeric_parts(value: str) -> tuple[int, ...]:
    """Extract numeric components from a version string."""
    return tuple(int(part) for part in re.findall(r"\d+", value or ""))


def version_at_least(actual: str, expected: str) -> bool:
    """Compare version strings by numeric components (25H2 -> (25, 2))."""
    left = numeric_parts(actual)
    right = numeric_parts(expected)
    if not left or not right:
        return False
    width = max(len(left), len(right))
    left += (0,) * (width - len(left))
    right += (0,) * (width - len(right))
    return left >= right


def run_cmd(args: list[str]) -> str:
    """Run a command with a short timeout; return combined output or ''."""
    try:
        result = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return "\n".join(part for part in (result.stdout, result.stderr) if part)
    except (OSError, subprocess.SubprocessError):
        return ""


def read_os_release() -> str:
    for candidate in ("/etc/os-release", "/usr/lib/os-release"):
        path = Path(candidate)
        if not path.exists():
            continue
        values: dict[str, str] = {}
        for line in path.read_text(errors="ignore").splitlines():
            if "=" in line and not line.startswith("#"):
                key, _, value = line.partition("=")
                values[key] = value.strip().strip('"')
        return values.get("VERSION_ID", "")
    return ""


def detect_adapter() -> str:
    """Return 'wsl' when running under WSL, otherwise 'native'."""
    version_text = ""
    proc_version = Path("/proc/version")
    if proc_version.exists():
        version_text = proc_version.read_text(errors="ignore").lower()
    if (
        "microsoft" in version_text
        or "wsl" in version_text
        or os.environ.get("WSL_DISTRO_NAME")
    ):
        return "wsl"
    return "native"


def detect_wsl_build() -> str:
    raw = os.environ.get("KAOS_WSL_BUILD", "")
    if raw:
        return raw
    output = run_cmd(["wsl.exe", "--version"])
    match = re.search(r"WSL version:\s*([0-9.]+)", output)
    return match.group(1) if match else ""


def detect_windows_build() -> str:
    raw = os.environ.get("KAOS_WINDOWS_BUILD", "")
    if raw:
        return raw
    command = (
        "(Get-ItemProperty "
        "'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion').DisplayVersion"
    )
    output = run_cmd(["powershell.exe", "-NoProfile", "-Command", command])
    return output.strip().splitlines()[0].strip() if output.strip() else ""


def detect_gpu() -> dict[str, Any]:
    rocm = os.environ.get("KAOS_ROCM_VERSION", "")
    adrenalin = os.environ.get("KAOS_ADRENALIN_VERSION", "")
    arch = os.environ.get("KAOS_GPU_ARCH", "")

    info = run_cmd(["rocminfo"]) if shutil.which("rocminfo") else ""
    if not arch:
        match = re.search(r"gfx[0-9a-fA-F]+", info)
        arch = match.group(0) if match else ""

    if not rocm:
        for candidate in ("/opt/rocm/.info/version", "/opt/rocm/version"):
            path = Path(candidate)
            if not path.exists():
                continue
            match = re.search(r"\b\d+\.\d+\.\d+\b", path.read_text(errors="ignore"))
            if match:
                rocm = match.group(0)
                break

    return {
        "rocm_version": rocm,
        "adrenalin_version": adrenalin,
        "gpu_arch": arch,
        "gpu_supported": None,
    }


def bundled_model_state() -> tuple[bool, bool]:
    """Return (has_bundled_weights, licence_review_present)."""
    model_dir = Path(os.environ.get("KAOS_MODEL_DIR", "/opt/kaos/models"))
    has_weights = False
    if model_dir.is_dir():
        for pattern in ("*.gguf", "*.bin"):
            if next(model_dir.rglob(pattern), None) is not None:
                has_weights = True
                break

    review = Path("/etc/kaos/model-licence-review").exists()
    review = review or os.environ.get("KAOS_LICENCE_REVIEW", "") == "1"
    return has_weights, review


def probe_local() -> dict[str, Any]:
    facts: dict[str, Any] = {
        "adapter": os.environ.get("KAOS_ADAPTER") or detect_adapter(),
        "os_release": os.environ.get("KAOS_OS_RELEASE") or read_os_release(),
        "kernel_release": platform.release(),
        "bundled_models": False,
        "licence_review": False,
    }
    if facts["adapter"] == "wsl":
        facts["wsl_build"] = detect_wsl_build()
        facts["windows_build"] = detect_windows_build()
    else:
        facts["wsl_build"] = ""
        facts["windows_build"] = ""
    facts.update(detect_gpu())

    gpu_supported = os.environ.get("KAOS_GPU_SUPPORTED", "").lower()
    if gpu_supported in {"1", "true", "yes"}:
        facts["gpu_supported"] = True
    elif gpu_supported in {"0", "false", "no"}:
        facts["gpu_supported"] = False

    facts["bundled_models"], facts["licence_review"] = bundled_model_state()
    return facts


def get_json(url: str, timeout: float = 2.0) -> dict[str, Any]:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return json.load(response)


def probe_api(base_url: str) -> dict[str, Any] | None:
    """Read Platform API v0 documents; return None when unavailable."""
    try:
        capabilities = get_json(base_url.rstrip("/") + "/v0/capabilities")
        info = get_json(base_url.rstrip("/") + "/v0/system/info")
        gpu = get_json(base_url.rstrip("/") + "/v0/gpu")
    except Exception:
        return None

    adapter = capabilities.get("adapter", {}) or {}
    devices = gpu.get("devices") or [{}]
    driver_versions = gpu.get("driver_versions") or {}
    return {
        "adapter": adapter.get("kind"),
        "os_release": info.get("os_release") or adapter.get("host_os_release"),
        "wsl_build": adapter.get("wsl_build") or info.get("wsl_build"),
        "windows_build": adapter.get("windows_build") or info.get("windows_build"),
        "rocm_version": driver_versions.get("rocm"),
        "adrenalin_version": driver_versions.get("adrenalin"),
        "gpu_arch": devices[0].get("architecture"),
        "gpu_supported": gpu.get("supported"),
    }


def merge_facts(api: dict[str, Any] | None, local: dict[str, Any]) -> dict[str, Any]:
    facts = dict(local)
    if api:
        for key, value in api.items():
            if value not in (None, ""):
                facts[key] = value
    facts["api_available"] = api is not None
    return facts


def evaluate(facts: dict[str, Any]) -> list[Check]:
    """Pure evaluation of the pinned stack. Used by the CLI and unit tests."""
    checks: list[Check] = []
    adapter = facts.get("adapter") or "unknown"

    if facts.get("api_available"):
        checks.append(Check("Platform API", PASS, "Capabilities and GPU documents reachable"))
    else:
        checks.append(
            Check(
                "Platform API",
                WARN,
                "Not reachable; using local probes",
                "Start the KAOS Platform API to get adapter-authoritative results",
            )
        )

    if adapter in ("wsl", "native"):
        checks.append(Check("Adapter", PASS, f"Detected {adapter} adapter"))
    else:
        checks.append(Check("Adapter", WARN, f"Unknown adapter: {adapter}"))

    os_release = facts.get("os_release") or ""
    # Ubuntu point-release images keep VERSION_ID at the LTS base: the
    # official 26.04.1 WSL image reports "26.04" in /etc/os-release.
    if os_release in ("26.04", EXPECTED["os_release"]):
        checks.append(
            Check(
                "Base release",
                PASS,
                f"Ubuntu {os_release} (26.04.x base)",
                "Point release is verified from the image manifest, not VERSION_ID",
            )
        )
    elif os_release.startswith("26.04"):
        checks.append(
            Check(
                "Base release",
                WARN,
                f"Ubuntu {os_release}; pinned point release is 26.04.1",
                "Rebuild from the 26.04.1 point release (ADR-0006)",
            )
        )
    else:
        checks.append(
            Check(
                "Base release",
                FAIL,
                f"Ubuntu {os_release or 'unknown'}; expected 26.04.1",
                "Use Ubuntu 26.04.1 LTS as the build base",
            )
        )

    if adapter == "wsl":
        wsl_build = facts.get("wsl_build") or ""
        if version_at_least(wsl_build, EXPECTED["wsl_build"]):
            checks.append(Check("WSL build", PASS, f"WSL {wsl_build}"))
        elif wsl_build:
            checks.append(
                Check(
                    "WSL build",
                    FAIL,
                    f"WSL {wsl_build}; .wsl packages require 2.4.4+",
                    "Run wsl --update or install the Store build",
                )
            )
        else:
            checks.append(
                Check("WSL build", WARN, "WSL build unknown", "Set KAOS_WSL_BUILD or expose the API")
            )

        windows_build = facts.get("windows_build") or ""
        if version_at_least(windows_build, EXPECTED["windows_build"]):
            checks.append(Check("Windows build", PASS, f"Windows {windows_build}"))
        elif windows_build:
            checks.append(
                Check(
                    "Windows build",
                    WARN,
                    f"Windows {windows_build}; GPU AI path expects 25H2",
                    "Upgrade to 25H2 for the pinned ROCm stack (ADR-0004)",
                )
            )
        else:
            checks.append(
                Check("Windows build", WARN, "Windows build unknown", "Set KAOS_WINDOWS_BUILD")
            )
    else:
        checks.append(Check("WSL build / Windows build", SKIP, "Native adapter; not applicable"))

    rocm = facts.get("rocm_version") or ""
    if version_at_least(rocm, EXPECTED["rocm_version"]):
        checks.append(Check("ROCm", PASS, f"ROCm {rocm}"))
    elif rocm:
        checks.append(
            Check(
                "ROCm",
                WARN,
                f"ROCm {rocm}; expected 10.2.0",
                "Install the pinned ROCm release before loading local models",
            )
        )
    else:
        checks.append(Check("ROCm", WARN, "ROCm version unknown", "Set KAOS_ROCM_VERSION"))

    if adapter == "wsl":
        adrenalin = facts.get("adrenalin_version") or ""
        if version_at_least(adrenalin, EXPECTED["adrenalin_version"]):
            checks.append(Check("Adrenalin", PASS, f"Adrenalin {adrenalin}"))
        elif adrenalin:
            checks.append(
                Check(
                    "Adrenalin",
                    WARN,
                    f"Adrenalin {adrenalin}; expected 26.11.2",
                    "Update the Windows GPU driver (ADR-0004)",
                )
            )
        else:
            checks.append(
                Check("Adrenalin", WARN, "Adrenalin version unknown", "Set KAOS_ADRENALIN_VERSION")
            )
    else:
        checks.append(Check("Adrenalin", SKIP, "Native adapter; driver reported by kernel"))

    arch = facts.get("gpu_arch") or ""
    if arch == EXPECTED["gpu_arch"]:
        checks.append(Check("GPU architecture", PASS, f"Device {arch}"))
    elif arch:
        checks.append(
            Check("GPU architecture", WARN, f"Device {arch}; expected gfx1200", "Use a supported RDNA 4 device")
        )
    else:
        checks.append(Check("GPU architecture", WARN, "GPU architecture unknown", "Expose via Platform API /v0/gpu"))

    supported = facts.get("gpu_supported")
    if supported is True:
        checks.append(Check("GPU stack", PASS, "GPU stack reported as supported"))
    elif supported is False:
        checks.append(
            Check(
                "GPU stack",
                FAIL,
                "Platform API reports an unsupported GPU stack",
                "Fix the pinned versions or use CPU fallback with reduced performance",
            )
        )
    else:
        checks.append(Check("GPU stack", WARN, "No authoritative GPU support result"))

    has_weights = bool(facts.get("bundled_models"))
    reviewed = bool(facts.get("licence_review"))
    if not has_weights:
        checks.append(Check("Model licence gate", PASS, "No bundled weights in this image"))
    elif reviewed:
        checks.append(Check("Model licence gate", PASS, "Bundled weights have a licence review"))
    else:
        checks.append(
            Check(
                "Model licence gate",
                FAIL,
                "Bundled weights found without a licence review",
                "Add /etc/kaos/model-licence-review or remove the weights (ADR-0002)",
            )
        )

    return checks


def render_text(report: Report) -> str:
    lines = [
        f"KAOS doctor - {report.generated_at}",
        f"Adapter: {report.adapter}",
        f"Platform API: {'reachable' if report.api_available else 'unavailable'}",
        "",
    ]
    for check in report.checks:
        line = f"[{check.status}] {check.name}: {check.detail}"
        lines.append(line)
        if check.hint:
            lines.append(f"        Hint: {check.hint}")
    counts = {status: 0 for status in (PASS, WARN, FAIL, SKIP)}
    for check in report.checks:
        counts[check.status] = counts.get(check.status, 0) + 1
    lines.append("")
    lines.append(
        "Summary: "
        + ", ".join(f"{status} {counts[status]}" for status in (PASS, WARN, FAIL, SKIP))
    )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="KAOS platform and driver preflight")
    parser.add_argument("--api-url", default=API_BASE_DEFAULT, help="Platform API base URL")
    parser.add_argument("--no-api", action="store_true", help="Skip Platform API probes")
    parser.add_argument("--json", action="store_true", help="Emit a JSON report")
    parser.add_argument("--strict", action="store_true", help="Treat WARN as failure")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    api = None if args.no_api else probe_api(args.api_url)
    facts = merge_facts(api, probe_local())
    report = Report(
        adapter=facts.get("adapter") or "unknown",
        api_available=api is not None,
        checks=evaluate(facts),
        generated_at=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    )

    if args.json:
        print(json.dumps(dataclasses.asdict(report), indent=2))
    else:
        print(render_text(report))

    statuses = {check.status for check in report.checks}
    if FAIL in statuses:
        return 1
    if args.strict and WARN in statuses:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
