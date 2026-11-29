"""Signed userspace lifecycle operations for KAOS (Phase 4 PoC).

The procedures validated on WSL are encoded here as explicit, inspectable
plans. Destructive actions are dry-run by default: a caller must pass
``--apply`` to execute a plan. Every plan is derived from a local manifest of
signed artifacts, never from mutable remote metadata.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kaos.connect import terminal_profile
from kaos.connect.paths import default_config_dir

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9+.-]*$")
VERSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
DIST_RE = "resolute"


class LifecycleError(Exception):
    """A lifecycle manifest or signed artifact failed validation."""


def manifest_path(path: Path | str | None = None) -> Path:
    return Path(path or os.environ.get("KAOS_UPDATE_MANIFEST") or (default_config_dir() / "update.json"))


@dataclass(frozen=True)
class ImageArtifact:
    version: str
    path: str
    sha256: str
    checksums: str
    signature: str
    keyring: str = ""

    @classmethod
    def from_dict(cls, version: str, data: Any) -> "ImageArtifact":
        if not isinstance(data, dict):
            raise LifecycleError(f"image {version!r} must be an object")
        if not VERSION_RE.fullmatch(version):
            raise LifecycleError(f"invalid image version: {version!r}")
        sha256 = str(data.get("sha256", "")).lower()
        if not SHA256_RE.fullmatch(sha256):
            raise LifecycleError(f"image {version!r} has an invalid SHA256")
        for field in ("path", "checksums", "signature"):
            if not str(data.get(field, "")).strip():
                raise LifecycleError(f"image {version!r} is missing {field}")
        return cls(
            version=version,
            path=str(data["path"]),
            sha256=sha256,
            checksums=str(data["checksums"]),
            signature=str(data["signature"]),
            keyring=str(data.get("keyring", "")),
        )


@dataclass(frozen=True)
class LifecycleManifest:
    path: Path
    distro: str
    packages: tuple[str, ...]
    repositories: dict[str, str]
    images: dict[str, ImageArtifact]
    keyring: str
    vhdx_dir: str
    data_paths: tuple[str, ...]
    terminal_settings: str = ""

    @classmethod
    def from_dict(cls, data: Any, source: Path) -> "LifecycleManifest":
        if not isinstance(data, dict):
            raise LifecycleError("lifecycle manifest top level must be an object")
        if str(data.get("version", "")) != "1.0":
            raise LifecycleError("lifecycle manifest version must be '1.0'")
        distro = str(data.get("distro", "")).strip()
        if not distro:
            raise LifecycleError("lifecycle manifest has no distro")
        packages = tuple(str(item) for item in data.get("packages", []))
        if not packages or any(not NAME_RE.fullmatch(item) for item in packages):
            raise LifecycleError("lifecycle manifest has invalid packages")
        repositories_data = data.get("repositories", {})
        if not isinstance(repositories_data, dict) or not repositories_data:
            raise LifecycleError("lifecycle manifest has no signed repositories")
        repositories: dict[str, str] = {}
        for version, value in repositories_data.items():
            if not VERSION_RE.fullmatch(str(version)) or not str(value).strip():
                raise LifecycleError(f"invalid repository entry: {version!r}")
            repositories[str(version)] = str(value)
        images_data = data.get("images", {})
        if not isinstance(images_data, dict):
            raise LifecycleError("lifecycle manifest images must be an object")
        images = {
            str(version): ImageArtifact.from_dict(str(version), value)
            for version, value in images_data.items()
        }
        keyring = str(data.get("keyring", "")).strip()
        if not keyring:
            raise LifecycleError("lifecycle manifest has no apt keyring")
        vhdx_dir = str(data.get("vhdx_dir", "")).strip()
        if not vhdx_dir:
            raise LifecycleError("lifecycle manifest has no vhdx_dir")
        data_paths = tuple(str(item) for item in data.get("data_paths", []))
        return cls(
            path=source,
            distro=distro,
            packages=packages,
            repositories=repositories,
            images=images,
            keyring=keyring,
            vhdx_dir=vhdx_dir,
            data_paths=data_paths,
            terminal_settings=str(data.get("terminal_settings", "")).strip(),
        )


def load_manifest(path: Path | str | None = None) -> LifecycleManifest:
    source = manifest_path(path)
    if not source.is_file():
        raise LifecycleError(f"lifecycle manifest not found: {source}")
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise LifecycleError(f"cannot read lifecycle manifest {source}: {error}") from error
    return LifecycleManifest.from_dict(data, source)


def _run(argv: list[str]) -> str:
    try:
        completed = subprocess.run(
            argv, capture_output=True, text=True, timeout=180, check=True
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise LifecycleError(f"command failed: {' '.join(argv)}: {error}") from error
    return completed.stdout.strip()


def _gpg_verify(signature: str, document: str, keyring: str = "") -> None:
    argv = ["gpg", "--batch", "--no-default-keyring"]
    if keyring:
        argv += ["--keyring", keyring]
    argv.append("--verify")
    argv.append(signature)
    if document:
        argv.append(document)
    _run(argv)


def verify_repository(repo_dir: str, keyring: str) -> bool:
    in_release = Path(repo_dir) / "dists" / DIST_RE / "InRelease"
    if not in_release.is_file():
        raise LifecycleError(f"missing signed repository metadata: {in_release}")
    _gpg_verify(str(in_release), "", keyring)
    return True


def verify_image(artifact: ImageArtifact) -> bool:
    image = Path(artifact.path)
    checksums = Path(artifact.checksums)
    signature = Path(artifact.signature)
    for label, path in (("image", image), ("checksums", checksums), ("signature", signature)):
        if not path.is_file():
            raise LifecycleError(f"missing signed {label}: {path}")
    _gpg_verify(str(signature), str(checksums), artifact.keyring)

    actual = hashlib.sha256(image.read_bytes()).hexdigest()
    if actual != artifact.sha256:
        raise LifecycleError(f"{image}: SHA256 mismatch with lifecycle manifest")
    expected = ""
    for line in checksums.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) == 2 and Path(parts[1]).name == image.name:
            expected = parts[0].lower()
            break
    if expected != actual:
        raise LifecycleError(f"{image}: SHA256 mismatch with signed checksums")
    return True


def installed_versions(packages: tuple[str, ...]) -> dict[str, dict[str, str]]:
    argv = ["dpkg-query", "-W", "-f=${Package}\\t${Version}\\t${db:Status-Abbrev}\\n"]
    argv.extend(packages)
    try:
        output = _run(argv)
    except LifecycleError:
        return {}
    result: dict[str, dict[str, str]] = {}
    for line in output.splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        result[parts[0]] = {"version": parts[1], "status": parts[2]}
    return result


def repository_versions(repo_dir: str, keyring: str) -> dict[str, str]:
    verify_repository(repo_dir, keyring)
    packages_file = Path(repo_dir) / "dists" / DIST_RE / "main" / "binary-amd64" / "Packages"
    if not packages_file.is_file():
        raise LifecycleError(f"missing signed package index: {packages_file}")
    versions: dict[str, str] = {}
    for stanza in packages_file.read_text(encoding="utf-8").split("\n\n"):
        name = version = ""
        for line in stanza.splitlines():
            if line.startswith("Package:"):
                name = line.split(":", 1)[1].strip()
            elif line.startswith("Version:"):
                version = line.split(":", 1)[1].strip()
        if name and version:
            versions[name] = version
    return versions


def check(manifest: LifecycleManifest) -> dict[str, Any]:
    report: dict[str, Any] = {
        "manifest": str(manifest.path),
        "distro": manifest.distro,
        "packages": installed_versions(manifest.packages),
        "repositories": {},
        "images": {},
    }
    for version, path in sorted(manifest.repositories.items()):
        try:
            versions = repository_versions(path, manifest.keyring)
            missing = [name for name in manifest.packages if versions.get(name) != version]
            report["repositories"][version] = {
                "verified": True,
                "path": path,
                "packages_missing": missing,
            }
        except LifecycleError as error:
            report["repositories"][version] = {"verified": False, "error": str(error)}
    for version, artifact in sorted(manifest.images.items()):
        try:
            report["images"][version] = {"verified": verify_image(artifact), "path": artifact.path}
        except LifecycleError as error:
            report["images"][version] = {"verified": False, "error": str(error)}
    if manifest.terminal_settings:
        try:
            report["terminal_profile"] = terminal_profile.probe(manifest.terminal_settings)
        except terminal_profile.TerminalProfileError as error:
            report["terminal_profile"] = {"error": str(error)}
    return report


def plan_rollback(
    manifest: LifecycleManifest, version: str, image: bool = False
) -> dict[str, Any]:
    if version not in manifest.repositories:
        raise LifecycleError(f"no signed repository for version {version!r}")
    versions = repository_versions(manifest.repositories[version], manifest.keyring)
    missing = [name for name in manifest.packages if versions.get(name) != version]
    if missing:
        raise LifecycleError(
            f"signed repository {version!r} is missing packages: {', '.join(missing)}"
        )
    steps: list[list[str]] = [
        [
            "apt-get",
            "install",
            "--allow-downgrades",
            "-y",
            *[f"{name}={version}" for name in manifest.packages],
        ]
    ]
    verified: dict[str, Any] = {"repository": version}
    if image:
        if version not in manifest.images:
            raise LifecycleError(f"no signed image for version {version!r}")
        artifact = manifest.images[version]
        verify_image(artifact)
        steps.extend(
            [
                ["wsl.exe", "--unregister", manifest.distro],
                [
                    "wsl.exe",
                    "--import",
                    manifest.distro,
                    manifest.vhdx_dir,
                    artifact.path,
                    "--version",
                    "2",
                ],
            ]
        )
        verified["image"] = version
    return {
        "action": "rollback",
        "version": version,
        "distro": manifest.distro,
        "dry_run": True,
        "verified": verified,
        "steps": steps,
    }


def plan_uninstall(manifest: LifecycleManifest) -> dict[str, Any]:
    steps: list[list[str]] = [
        ["apt-get", "purge", "-y", *manifest.packages],
        ["wsl.exe", "--unregister", manifest.distro],
    ]
    if manifest.terminal_settings:
        steps.append(
            [
                sys.executable,
                "-m",
                "kaos.connect.terminal_profile",
                "--settings",
                manifest.terminal_settings,
                "remove",
            ]
        )
    return {
        "action": "uninstall",
        "distro": manifest.distro,
        "dry_run": True,
        "steps": steps,
        "data_paths": list(manifest.data_paths),
        "terminal_settings": manifest.terminal_settings,
    }


def apply_steps(steps: list[list[str]]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for argv in steps:
        try:
            output = _run(argv)
        except LifecycleError as error:
            results.append({"argv": argv, "error": str(error)})
            raise
        results.append({"argv": argv, "returncode": 0, "output": output})
    return results


def apply_plan(plan: dict[str, Any]) -> dict[str, Any]:
    results = apply_steps(list(plan.get("steps", [])))
    return {
        "action": plan.get("action"),
        "version": plan.get("version"),
        "applied": True,
        "results": results,
    }


def apply_uninstall(plan: dict[str, Any]) -> dict[str, Any]:
    results = apply_steps(list(plan.get("steps", [])))
    retained = {path: Path(path).exists() for path in plan.get("data_paths", [])}
    return {
        "action": "uninstall",
        "applied": True,
        "results": results,
        "data_retained": retained,
        "ok": all(retained.values()) if retained else True,
    }
