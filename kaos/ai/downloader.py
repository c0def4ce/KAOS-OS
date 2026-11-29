"""Resumable HTTPS downloader with SHA256 verification."""

from __future__ import annotations

import hashlib
import os
import urllib.request
from pathlib import Path

CHUNK_SIZE = 1024 * 1024


class DownloadError(Exception):
    pass


def sha256_file(path: Path | str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_file(path: Path | str, expected_sha256: str) -> tuple[bool, str]:
    actual = sha256_file(path)
    if actual.lower() != expected_sha256.lower():
        return False, f"checksum mismatch: expected {expected_sha256}, got {actual}"
    return True, f"checksum OK ({actual})"


def download_file(
    url: str,
    destination: Path | str,
    expected_sha256: str | None = None,
    timeout: float = 30.0,
) -> Path:
    """Download with Range resume, verify, then atomically rename into place."""
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    existing = part.stat().st_size if part.exists() else 0

    headers = {"Range": f"bytes={existing}-"} if existing else {}
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = getattr(response, "status", 200)
            mode = "ab" if status == 206 and existing else "wb"
            with open(part, mode) as stream:
                while chunk := response.read(CHUNK_SIZE):
                    stream.write(chunk)
    except urllib.error.HTTPError as error:
        if error.code != 416 or not existing:
            raise DownloadError(f"download failed: HTTP {error.code}") from error

    if expected_sha256:
        valid, detail = verify_file(part, expected_sha256)
        if not valid:
            part.unlink(missing_ok=True)
            raise DownloadError(detail)

    part.replace(target)
    return target
