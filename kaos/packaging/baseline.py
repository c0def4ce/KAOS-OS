"""Shared signed package baseline for WSL and native images (ADR-0003).

The manifest lists one versioned set of open-source packages drawn from the
signed Ubuntu archive and one set of KAOS packages drawn from the signed KAOS
apt repository. WSL first boot installs the upstream set; the native image
installs the same upstream set plus the KAOS packages allowed for its adapter.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kaos.desktop.licensing import is_upstream_binary

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BASELINE = ROOT / "docs" / "packaging" / "common-baseline.json"
DEFAULT_DESKTOP_PACKAGES = ROOT / "docs" / "desktop" / "packages.json"
DEFAULT_LICENSES = ROOT / "docs" / "desktop" / "licenses.json"
DEFAULT_STABLE_PLAN = ROOT / "docs" / "release" / "stable-v1-plan.json"
BASELINE_COVERED_PLANS = frozenset(
    {
        "installer-calamares",
        "plasma-desktop",
        "developer-toolchains",
        "media-codecs",
    }
)

VALID_ADAPTERS = ("wsl", "native")
VALID_SOURCE_KINDS = ("upstream", "kaos")
VALID_BASELINE_STATUSES = ("planned", "active")
VALID_PACKAGE_STATUSES = ("declared", "planned", "signed")
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9+.-]*$")
SPDX_RE = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9.+-]*"
    r"(?:\s+(?:OR|AND)\s+[A-Za-z0-9][A-Za-z0-9.+-]*)*$"
)


class BaselineError(Exception):
    """A shared baseline manifest is missing, malformed or inconsistent."""


@dataclass(frozen=True)
class SourceRecord:
    id: str
    kind: str
    uri: str
    suite: str
    components: tuple[str, ...]
    signed_by: str


@dataclass(frozen=True)
class PackageRecord:
    name: str
    source: str
    spdx: str
    adapters: tuple[str, ...]
    status: str
    purpose: str = ""
    policy: str = "ADR-0003"
    component: str = ""


@dataclass(frozen=True)
class BaselineManifest:
    version: str
    policy: str
    status: str
    release_ready: bool
    distribution: str
    distribution_version: str
    suite: str
    architectures: tuple[str, ...]
    adapters: tuple[str, ...]
    sources: tuple[SourceRecord, ...]
    packages: tuple[PackageRecord, ...]
    path: Path = DEFAULT_BASELINE


def manifest_path(path: Path | str | None = None) -> Path:
    return Path(path or os.environ.get("KAOS_COMMON_BASELINE", DEFAULT_BASELINE))


def load(path: Path | str | None = None) -> BaselineManifest:
    source = manifest_path(path)
    if not source.is_file():
        raise BaselineError(f"common baseline manifest not found: {source}")
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeError) as error:
        raise BaselineError(f"{source}: invalid JSON: {error}") from error
    if not isinstance(data, dict):
        raise BaselineError(f"{source}: top level must be an object")

    base = data.get("base", {})
    if not isinstance(base, dict):
        raise BaselineError(f"{source}: base must be an object")
    architectures = tuple(str(item) for item in base.get("architectures", []))
    adapters = tuple(str(item) for item in data.get("adapters", []))

    sources: list[SourceRecord] = []
    for item in data.get("sources", []):
        if not isinstance(item, dict):
            raise BaselineError(f"{source}: source entry must be an object")
        source_id = str(item.get("id", ""))
        if not source_id:
            raise BaselineError(f"{source}: source entry has no id")
        sources.append(
            SourceRecord(
                id=source_id,
                kind=str(item.get("kind", "")),
                uri=str(item.get("uri", "")),
                suite=str(item.get("suite", "")),
                components=tuple(str(part) for part in item.get("components", [])),
                signed_by=str(item.get("signed_by", "")),
            )
        )

    packages: list[PackageRecord] = []
    for item in data.get("packages", []):
        if not isinstance(item, dict):
            raise BaselineError(f"{source}: package entry must be an object")
        name = str(item.get("name", ""))
        if not NAME_RE.fullmatch(name):
            raise BaselineError(f"{source}: invalid package name {name!r}")
        packages.append(
            PackageRecord(
                name=name,
                source=str(item.get("source", "")),
                spdx=str(item.get("spdx", "")),
                adapters=tuple(str(part) for part in item.get("adapters", [])),
                status=str(item.get("status", "")),
                purpose=str(item.get("purpose", "")),
                policy=str(item.get("policy", "ADR-0003")),
                component=str(item.get("component", "")),
            )
        )

    ready = data.get("release_ready", False)
    if not isinstance(ready, bool):
        raise BaselineError(f"{source}: release_ready must be a boolean")

    return BaselineManifest(
        version=str(data.get("version", "")),
        policy=str(data.get("policy", "")),
        status=str(data.get("status", "")),
        release_ready=ready,
        distribution=str(base.get("distribution", "")),
        distribution_version=str(base.get("version", "")),
        suite=str(base.get("suite", "")),
        architectures=architectures,
        adapters=adapters,
        sources=tuple(sources),
        packages=tuple(packages),
        path=source,
    )


def _desktop_packages(path: Path | str) -> tuple[list[str], dict[str, dict[str, Any]]]:
    source = Path(path)
    if not source.is_file():
        return [f"desktop package manifest not found: {source}"], {}
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeError) as error:
        return [f"desktop package manifest: invalid JSON: {error}"], {}
    entries = data.get("packages", [])
    if not isinstance(entries, list):
        return ["desktop package manifest: packages must be an array"], {}
    result: dict[str, dict[str, Any]] = {}
    for entry in entries:
        if isinstance(entry, dict) and isinstance(entry.get("name"), str):
            result[entry["name"]] = entry
    return [], result


def _licence_components(path: Path | str) -> tuple[list[str], dict[str, dict[str, Any]]]:
    source = Path(path)
    if not source.is_file():
        return [f"licence manifest not found: {source}"], {}
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeError) as error:
        return [f"licence manifest: invalid JSON: {error}"], {}
    entries = data.get("components", [])
    if not isinstance(entries, list):
        return ["licence manifest: components must be an array"], {}
    result: dict[str, dict[str, Any]] = {}
    for entry in entries:
        if isinstance(entry, dict) and isinstance(entry.get("name"), str):
            result[entry["name"]] = entry
    return [], result


def validate(
    path: Path | str | None = None,
    desktop_packages: Path | str | None = None,
    licenses: Path | str | None = None,
) -> tuple[list[str], BaselineManifest | None]:
    """Return (issues, manifest). Any issue blocks baseline consumption."""
    try:
        manifest = load(path)
    except BaselineError as error:
        return [str(error)], None

    issues: list[str] = []
    if not manifest.version:
        issues.append("common baseline version is required")
    if manifest.policy != "ADR-0003":
        issues.append(f"common baseline policy must be ADR-0003, got {manifest.policy!r}")
    if manifest.status not in VALID_BASELINE_STATUSES:
        issues.append(f"invalid baseline status: {manifest.status!r}")
    if manifest.distribution != "ubuntu":
        issues.append(f"base distribution must be ubuntu, got {manifest.distribution!r}")
    if manifest.distribution_version != "26.04.1":
        issues.append(f"base version must be 26.04.1 (ADR-0006), got {manifest.distribution_version!r}")
    if manifest.suite != "resolute":
        issues.append(f"base suite must be resolute, got {manifest.suite!r}")
    if "amd64" not in manifest.architectures:
        issues.append("base architectures must include amd64")
    if set(manifest.adapters) != set(VALID_ADAPTERS):
        issues.append(f"adapters must cover {', '.join(VALID_ADAPTERS)}")

    seen_sources: set[str] = set()
    for source in manifest.sources:
        if source.id in seen_sources:
            issues.append(f"duplicate source: {source.id}")
        seen_sources.add(source.id)
        if source.kind not in VALID_SOURCE_KINDS:
            issues.append(f"{source.id}: invalid source kind {source.kind!r}")
        if not source.uri:
            issues.append(f"{source.id}: source uri is required")
        if not source.suite:
            issues.append(f"{source.id}: source suite is required")
        if not source.components:
            issues.append(f"{source.id}: source components are required")
        if not source.signed_by.startswith("/etc/apt/keyrings/"):
            issues.append(f"{source.id}: signed_by must be under /etc/apt/keyrings")

    if not manifest.sources:
        issues.append("common baseline has no sources")

    desktop_issues, desktop = _desktop_packages(
        desktop_packages or DEFAULT_DESKTOP_PACKAGES
    )
    issues.extend(desktop_issues)

    licence_issues, licence_components = _licence_components(
        licenses or DEFAULT_LICENSES
    )
    issues.extend(licence_issues)

    seen_packages: set[str] = set()
    for package in manifest.packages:
        if package.name in seen_packages:
            issues.append(f"duplicate package: {package.name}")
        seen_packages.add(package.name)
        if package.source not in seen_sources:
            issues.append(f"{package.name}: unknown source {package.source!r}")
        if not package.adapters or not set(package.adapters) <= set(VALID_ADAPTERS):
            issues.append(f"{package.name}: invalid adapters {package.adapters!r}")
        if not SPDX_RE.fullmatch(package.spdx):
            issues.append(f"{package.name}: invalid SPDX expression {package.spdx!r}")
        if package.status not in VALID_PACKAGE_STATUSES:
            issues.append(f"{package.name}: invalid status {package.status!r}")
        if package.policy not in ("ADR-0003", "ADR-0009"):
            issues.append(f"{package.name}: invalid policy {package.policy!r}")

        source_kind = next(
            (item.kind for item in manifest.sources if item.id == package.source), ""
        )
        if source_kind == "upstream" and package.status not in ("declared", "signed"):
            issues.append(
                f"{package.name}: upstream packages must be declared or signed, got {package.status!r}"
            )
        if source_kind == "kaos":
            if package.status not in ("planned", "signed"):
                issues.append(
                    f"{package.name}: KAOS packages must be planned or signed, got {package.status!r}"
                )
            entry = desktop.get(package.name)
            if entry is None:
                issues.append(f"{package.name}: missing from docs/desktop/packages.json")
            else:
                if str(entry.get("spdx", "")) != package.spdx:
                    issues.append(
                        f"{package.name}: SPDX differs from desktop package manifest"
                    )
                if set(entry.get("adapters", [])) != set(package.adapters):
                    issues.append(
                        f"{package.name}: adapters differ from desktop package manifest"
                    )
                if str(entry.get("status", "")) not in VALID_PACKAGE_STATUSES:
                    issues.append(f"{package.name}: desktop manifest has invalid status")

        if package.policy == "ADR-0009":
            if source_kind != "upstream":
                issues.append(f"{package.name}: ADR-0009 requires an upstream source")
            if set(package.adapters) != {"native"}:
                issues.append(f"{package.name}: ADR-0009 packages are native-only")
            component = licence_components.get(package.component)
            if component is None:
                issues.append(
                    f"{package.name}: ADR-0009 component {package.component!r} "
                    "missing from licence manifest"
                )
            else:
                if not is_upstream_binary(component):
                    issues.append(
                        f"{package.name}: ADR-0009 component must be a native-only upstream binary"
                    )
                if str(component.get("spdx", "")) != package.spdx:
                    issues.append(
                        f"{package.name}: SPDX differs from licence manifest"
                    )

    for adapter in VALID_ADAPTERS:
        upstream = [
            item
            for item in manifest.packages
            if adapter in item.adapters
            and next(
                (source.kind for source in manifest.sources if source.id == item.source),
                "",
            )
            == "upstream"
        ]
        if not upstream:
            issues.append(f"adapter {adapter!r} has no common upstream packages")

    if manifest.release_ready:
        if manifest.status != "active":
            issues.append("release_ready requires baseline status 'active'")
        for package in manifest.packages:
            if package.status != "signed":
                issues.append(
                    f"{package.name}: release_ready requires status 'signed', got {package.status!r}"
                )
        if not data_release_ready(desktop_packages or DEFAULT_DESKTOP_PACKAGES):
            issues.append("release_ready requires the desktop package manifest to be ready")

    return issues, manifest


def data_release_ready(path: Path | str) -> bool:
    source = Path(path)
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeError):
        return False
    return data.get("release_ready") is True


def plan(
    adapter: str, path: Path | str | None = None
) -> dict[str, Any]:
    """Return the install plan for one adapter, or raise on an invalid manifest."""
    if adapter not in VALID_ADAPTERS:
        raise BaselineError(f"invalid adapter: {adapter!r}")
    issues, manifest = validate(path)
    if issues:
        raise BaselineError("; ".join(issues))
    assert manifest is not None

    upstream: list[str] = []
    kaos: list[str] = []
    source_ids: set[str] = set()
    for package in manifest.packages:
        if adapter not in package.adapters:
            continue
        source_ids.add(package.source)
        kind = next(
            item.kind for item in manifest.sources if item.id == package.source
        )
        if kind == "upstream":
            upstream.append(package.name)
        elif kind == "kaos":
            kaos.append(package.name)

    return {
        "adapter": adapter,
        "version": manifest.version,
        "distribution": f"{manifest.distribution} {manifest.distribution_version}",
        "suite": manifest.suite,
        "architectures": list(manifest.architectures),
        "sources": sorted(source_ids),
        "upstream_packages": upstream,
        "kaos_packages": kaos,
    }


def validate_stable_plan_coverage(
    path: Path | str | None = None,
    plan_path: Path | str | None = None,
) -> list[str]:
    """Check that declared stable-plane inputs exist in the common baseline.

    Only planes that are explicitly manifest-backed are checked. A plane stays
    planned until its own end-to-end validation evidence exists; this check
    prevents an inventory from silently drifting away from the stable plan.
    """
    try:
        manifest = load(path)
    except BaselineError as error:
        return [str(error)]

    source = Path(plan_path or os.environ.get("KAOS_STABLE_PLAN", DEFAULT_STABLE_PLAN))
    try:
        document = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeError) as error:
        return [f"stable plan: cannot read {source}: {error}"]
    planes = document.get("planes", []) if isinstance(document, dict) else []
    if not isinstance(planes, list):
        return ["stable plan: planes must be an array"]

    declared = {item.name: item for item in manifest.packages}
    issues: list[str] = []
    for plane in planes:
        if not isinstance(plane, dict):
            continue
        plane_id = str(plane.get("id", ""))
        if plane_id not in BASELINE_COVERED_PLANS:
            continue
        expected_adapters = {
            str(item)
            for item in plane.get("adapters", [])
            if isinstance(item, str) and item
        }
        for item in plane.get("inputs", []):
            if not isinstance(item, str) or not item:
                continue
            record = declared.get(item)
            if record is None:
                issues.append(f"{plane_id}: baseline missing input {item!r}")
                continue
            if expected_adapters and set(record.adapters) != expected_adapters:
                issues.append(
                    f"{plane_id}: input {item!r} adapters "
                    f"{sorted(record.adapters)!r} do not match plane adapters "
                    f"{sorted(expected_adapters)!r}"
                )
    return issues
