#!/usr/bin/env python3
"""Verify downloaded Ubuntu images against the official SHA256SUMS file.

The GPG signature (SHA256SUMS.gpg) must be verified separately on a host
with GnuPG and the Ubuntu signing key. This script checks integrity, not
authenticity, and never downloads anything itself.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
EXTERNALS = ROOT / "externals"
SOURCE = "https://releases.ubuntu.com/26.04/"
WSL_IMAGE = "ubuntu-26.04.1-wsl-amd64.wsl"
CHUNK = 1024 * 1024


def expected_hashes(sums_path: Path | str) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for line in Path(sums_path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        hashes[parts[1].lstrip("*")] = parts[0].lower()
    return hashes


def sha256(path: Path | str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify(
    externals: Path | str = EXTERNALS,
    required: tuple[str, ...] = (),
) -> dict[str, Any]:
    directory = Path(externals)
    sums = directory / "SHA256SUMS"
    result: dict[str, Any] = {
        "directory": str(directory),
        "sums_present": sums.exists(),
        "files": {},
        "ok": False,
    }
    if not sums.exists():
        result["error"] = "SHA256SUMS is missing"
        return result

    expected = expected_hashes(sums)
    present = sorted(path.name for path in directory.iterdir() if path.is_file())
    targets = sorted(set(present) & set(expected))
    for name in required:
        if name not in targets:
            targets.append(name)
    targets = sorted(set(targets))

    for name in targets:
        path = directory / name
        if not path.exists():
            result["files"][name] = {"present": False, "ok": False, "error": "missing"}
            continue
        actual = sha256(path)
        valid = actual.lower() == expected[name].lower()
        result["files"][name] = {
            "present": True,
            "ok": valid,
            "size_bytes": path.stat().st_size,
            "sha256": actual,
            "expected_sha256": expected[name],
        }
    result["ok"] = (
        bool(result["files"])
        and all(item["ok"] for item in result["files"].values())
    )
    return result


def write_manifest(externals: Path | str = EXTERNALS, result: dict[str, Any] | None = None) -> Path:
    directory = Path(externals)
    report = result or verify(directory)
    manifest = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "source": SOURCE,
        "integrity": "SHA256SUMS verified locally",
        "authenticity": "SHA256SUMS.gpg not verified on this host",
        "files": report["files"],
    }
    path = directory / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify downloaded Ubuntu images")
    parser.add_argument("--externals", default=str(EXTERNALS))
    parser.add_argument("--require-wsl", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--write-manifest", action="store_true")
    args = parser.parse_args(argv)

    required = (WSL_IMAGE,) if args.require_wsl else ()
    report = verify(args.externals, required)
    if args.write_manifest and report["ok"]:
        path = write_manifest(args.externals, report)
        if not args.json:
            print(f"Wrote {path}")

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"Externals: {report['directory']}")
        for name, item in report["files"].items():
            state = "OK" if item["ok"] else "FAIL"
            detail = item.get("error") or (
                f"{item['size_bytes']} bytes, sha256={item['sha256']}"
            )
            print(f"[{state}] {name}: {detail}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
