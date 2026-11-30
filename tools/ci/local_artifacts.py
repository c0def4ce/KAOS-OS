#!/usr/bin/env python3
"""Verify large signed artifacts that are intentionally kept outside git."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RECORD = ROOT / "docs" / "release" / "local-artifacts.json"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_DIGEST_CACHE: dict[tuple[str, int, int], str] = {}


def file_sha256(path: Path) -> str:
    """Hash a large artifact by streaming it, once per unchanged file state."""
    stat = path.stat()
    key = (str(path.resolve()), stat.st_size, stat.st_mtime_ns)
    digest = _DIGEST_CACHE.get(key)
    if digest is None:
        hasher = hashlib.sha256()
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1 << 20), b""):
                hasher.update(block)
        digest = hasher.hexdigest()
        _DIGEST_CACHE[key] = digest
    return digest


def record_path(path: Path | str | None = None) -> Path:
    return Path(path or DEFAULT_RECORD)


def load(path: Path | str | None = None) -> dict[str, Any]:
    source = record_path(path)
    if not source.is_file():
        raise FileNotFoundError(f"local artifact record not found: {source}")
    document = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise ValueError("local artifact record top level must be an object")
    return document


def _safe_target(root: Path, relative: str) -> Path | None:
    target = (root / relative).resolve()
    root = root.resolve()
    if target != root and root not in target.parents:
        return None
    return target


def inspect_document(
    document: dict[str, Any],
    root: Path | str | None = None,
    require_present: bool = False,
) -> tuple[list[str], list[str]]:
    """Return (issues, skipped) for the recorded local artifacts."""
    root = Path(root or ROOT)
    issues: list[str] = []
    skipped: list[str] = []

    if str(document.get("version", "")) != "1.0":
        issues.append("local artifacts version must be '1.0'")
    artifacts = document.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        issues.append("artifacts must be a non-empty array")
        return issues, skipped

    seen: set[str] = set()
    for index, artifact in enumerate(artifacts):
        label = f"local_artifacts[{index}]"
        if not isinstance(artifact, dict):
            issues.append(f"{label} must be an object")
            continue
        relative = str(artifact.get("path", "")).strip()
        if not relative or relative in seen:
            issues.append(f"{label}: missing or duplicate path {relative!r}")
            continue
        seen.add(relative)
        if artifact.get("local_only") is not True:
            issues.append(f"{label}: local_only must be true")
        expected = str(artifact.get("sha256", "")).strip().lower()
        if not SHA256_RE.fullmatch(expected):
            issues.append(f"{label}: sha256 must be 64 lowercase hex characters")
            continue

        target = _safe_target(root, relative)
        if target is None:
            issues.append(f"{label}: unsafe path {relative!r}")
            continue
        if not target.is_file():
            if require_present:
                issues.append(f"{label}: required artifact is absent: {relative}")
            else:
                skipped.append(f"{relative}: absent outside local validation host")
            continue
        actual = file_sha256(target)
        if actual != expected:
            issues.append(
                f"{label}: {relative} sha256 expected {expected}, got {actual}"
            )
        else:
            skipped.append(f"{relative}: verified locally")

    return issues, skipped


def inspect(
    path: Path | str | None = None,
    root: Path | str | None = None,
    require_present: bool = False,
) -> tuple[list[str], list[str]]:
    try:
        return inspect_document(load(path), root, require_present)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        return [str(error)], []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify KAOS local-only artifacts")
    parser.add_argument("--path", help="path to local-artifacts.json")
    parser.add_argument("--require-present", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    issues, skipped = inspect(args.path, require_present=args.require_present)
    if args.json:
        print(
            json.dumps(
                {"ok": not issues, "issues": issues, "skipped": skipped}, indent=2
            )
        )
    else:
        print(f"Local artifacts: {'OK' if not issues else 'FAILED'}")
        for item in issues:
            print(f"  ERROR: {item}")
        for item in skipped:
            print(f"  SKIP: {item}")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
