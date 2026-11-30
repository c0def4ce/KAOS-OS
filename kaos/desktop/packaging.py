"""Native desktop package manifest and release gate (ADR-0007).

The manifest records which package provides each catalogued desktop app, the
allowed adapters, and the SPDX choice made from the component licence manifest.
It is offline PoC metadata: no Qt/KDE packages are downloaded or built here.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .licensing import (
    compatible,
    is_upstream_binary,
    validate as validate_licences,
)

DEFAULT_PACKAGES = (
    Path(__file__).resolve().parents[2] / "docs" / "desktop" / "packages.json"
)
DEFAULT_COMPONENTS = (
    Path(__file__).resolve().parents[2] / "docs" / "desktop" / "licenses.json"
)
VALID_ADAPTERS = frozenset({"wsl", "native"})
VALID_STATUSES = frozenset({"planned", "building", "packaged", "signed"})
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9+.-]*$")


class PackageManifestError(Exception):
    """A package manifest is missing, malformed, or not release-ready."""


@dataclass(frozen=True)
class PackageRecord:
    name: str
    app_id: str
    component: str
    spdx: str
    adapters: tuple[str, ...]
    status: str
    source: str = ""
    requires: tuple[str, ...] = ()
    notes: str = ""

    @classmethod
    def from_dict(cls, data: Any) -> "PackageRecord":
        if not isinstance(data, dict):
            raise PackageManifestError("package entry must be an object")
        name = str(data.get("name", ""))
        if not NAME_RE.fullmatch(name):
            raise PackageManifestError(f"invalid package name: {name!r}")
        app_id = str(data.get("app_id", ""))
        if not app_id:
            raise PackageManifestError(f"package {name!r} has no app_id")
        component = str(data.get("component", ""))
        if not component:
            raise PackageManifestError(f"package {name!r} has no component")
        spdx = str(data.get("spdx", ""))
        if not spdx:
            raise PackageManifestError(f"package {name!r} has no SPDX identifier")
        adapters = tuple(str(item) for item in data.get("adapters", []))
        if not adapters or not set(adapters) <= VALID_ADAPTERS:
            raise PackageManifestError(
                f"package {name!r} has invalid adapters: {adapters!r}"
            )
        status = str(data.get("status", "planned"))
        if status not in VALID_STATUSES:
            raise PackageManifestError(
                f"package {name!r} has invalid status: {status!r}"
            )
        requires = tuple(str(item) for item in data.get("requires", []))
        return cls(
            name=name,
            app_id=app_id,
            component=component,
            spdx=spdx,
            adapters=adapters,
            status=status,
            source=str(data.get("source", "")),
            requires=requires,
            notes=str(data.get("notes", "")),
        )

    @property
    def signed(self) -> bool:
        return self.status == "signed"


@dataclass(frozen=True)
class PackageManifest:
    version: str
    policy: str
    release_ready: bool
    packages: tuple[PackageRecord, ...]
    components_ref: str = "licenses.json"
    path: Path = field(default=DEFAULT_PACKAGES)

    def by_app(self, app_id: str) -> PackageRecord | None:
        return next((item for item in self.packages if item.app_id == app_id), None)


def manifest_path(path: Path | str | None = None) -> Path:
    return Path(
        path or os.environ.get("KAOS_DESKTOP_PACKAGES", DEFAULT_PACKAGES)
    )


def load(path: Path | str | None = None) -> PackageManifest:
    manifest = manifest_path(path)
    if not manifest.exists():
        raise PackageManifestError(f"package manifest not found: {manifest}")
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeError) as error:
        raise PackageManifestError(f"{manifest}: invalid JSON: {error}") from error
    if not isinstance(data, dict):
        raise PackageManifestError(f"{manifest}: top level must be an object")
    ready = data.get("release_ready", False)
    if not isinstance(ready, bool):
        raise PackageManifestError(f"{manifest}: release_ready must be a boolean")
    entries = data.get("packages", [])
    if not isinstance(entries, list) or not entries:
        raise PackageManifestError(f"{manifest}: packages must be a non-empty array")
    packages = tuple(PackageRecord.from_dict(item) for item in entries)
    return PackageManifest(
        version=str(data.get("version", "0")),
        policy=str(data.get("policy", "")),
        release_ready=ready,
        packages=packages,
        components_ref=str(data.get("components_ref", "licenses.json")),
        path=manifest,
    )


def validate(
    path: Path | str | None = None,
    licenses_path: Path | str | None = None,
) -> tuple[list[str], PackageManifest | None]:
    """Return (issues, manifest). Any issue blocks a native release."""
    try:
        manifest = load(path)
    except PackageManifestError as error:
        return [str(error)], None

    issues: list[str] = []
    if manifest.policy != "ADR-0007":
        issues.append(f"package policy must be ADR-0007, got {manifest.policy!r}")

    component_path = Path(licenses_path or manifest.path.parent / manifest.components_ref)
    licence_issues, components = validate_licences(component_path)
    issues.extend(f"licence manifest: {issue}" for issue in licence_issues)
    component_map = {
        str(item.get("name", "")): item
        for item in components
        if isinstance(item, dict)
    }
    component_names = set(component_map)

    try:
        from .session import AppCatalog

        apps = {app.id: app for app in AppCatalog().list()}
        app_ids = set(apps)
        full_session_ids = {
            app_id for app_id, app in apps.items() if app.full_session
        }
    except Exception as error:
        issues.append(f"cannot load desktop app catalog: {error}")
        app_ids = set()
        full_session_ids = set()

    seen_names: set[str] = set()
    seen_app_ids: set[str] = set()
    for package in manifest.packages:
        if package.name in seen_names:
            issues.append(f"duplicate package: {package.name}")
        seen_names.add(package.name)
        if package.app_id in seen_app_ids:
            issues.append(f"duplicate app_id: {package.app_id}")
        seen_app_ids.add(package.app_id)
        if app_ids and package.app_id not in app_ids:
            issues.append(f"{package.name}: unknown app_id {package.app_id!r}")
        if package.app_id in full_session_ids:
            if "wsl" in package.adapters:
                issues.append(
                    f"{package.name}: full desktop session cannot be a WSL package (ADR-0001)"
                )
            if "native" not in package.adapters:
                issues.append(
                    f"{package.name}: full desktop session requires the native adapter"
                )
        component = component_map.get(package.component, {})
        if package.component not in component_names:
            issues.append(
                f"{package.name}: component {package.component!r} missing from licence manifest"
            )
        if is_upstream_binary(component):
            if "wsl" in package.adapters:
                issues.append(
                    f"{package.name}: upstream Plasma binaries are native-only (ADR-0001/ADR-0009)"
                )
            if str(component.get("spdx", "")) != package.spdx:
                issues.append(
                    f"{package.name}: SPDX differs from upstream binary component entry"
                )
        elif not compatible(package.spdx):
            issues.append(
                f"{package.name}: SPDX expression not allowed by ADR-0007: {package.spdx}"
            )
        for required in package.requires:
            if required not in component_names:
                issues.append(
                    f"{package.name}: required component {required!r} missing from licence manifest"
                )

    missing = sorted(app_ids - seen_app_ids)
    for app_id in missing:
        issues.append(f"no package declared for app {app_id!r}")

    if manifest.release_ready:
        for package in manifest.packages:
            if not package.signed:
                issues.append(
                    f"{package.name}: release_ready requires status 'signed', got {package.status!r}"
                )

    return issues, manifest


def require_release_ready(
    app_id: str, path: Path | str | None = None
) -> PackageRecord:
    """Return the signed package for an app or fail closed."""
    issues, manifest = validate(path)
    if issues:
        raise PackageManifestError("; ".join(issues))
    assert manifest is not None
    package = manifest.by_app(app_id)
    if package is None:
        raise PackageManifestError(f"no package declared for app {app_id!r}")
    if not manifest.release_ready or not package.signed:
        raise PackageManifestError(
            f"{app_id}: package {package.name!r} is not release-ready "
            f"(status={package.status}, release_ready={manifest.release_ready})"
        )
    return package
