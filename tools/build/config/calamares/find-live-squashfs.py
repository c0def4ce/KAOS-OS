#!/usr/bin/env python3

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path


MEDIA_FILESYSTEMS = {"iso9660", "udf"}


def mountpoints(arguments: list[str]) -> list[Path]:
    if arguments:
        return [Path(value) for value in arguments]

    candidates = [
        Path("/run/live/medium"),
        Path("/lib/live/mount/medium"),
        Path("/run/live/fromiso"),
        Path("/cdrom"),
        Path("/media/cdrom"),
        Path("/mnt/cdrom"),
    ]
    try:
        result = subprocess.run(
            ["/usr/bin/findmnt", "-rn", "-t", "iso9660,udf", "-o", "TARGET"],
            check=False,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        return candidates

    if result.returncode == 0:
        candidates.extend(Path(line) for line in result.stdout.splitlines() if line)
    return candidates


def source_in(mountpoints: list[Path]) -> Path | None:
    for mountpoint in mountpoints:
        source = mountpoint / "live" / "filesystem.squashfs"
        if source.is_file():
            return source
    return None


def mount_unmounted_media(
    mount_root: Path,
    run: Callable[..., subprocess.CompletedProcess[str]],
) -> Path | None:
    try:
        devices = run(
            ["/usr/bin/lsblk", "-nrpo", "NAME,FSTYPE"],
            check=False,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError as error:
        print(f"Could not inspect unmounted live media: {error}", file=sys.stderr)
        return None

    if devices.returncode != 0:
        print(f"Could not inspect block devices: {devices.stderr.strip()}", file=sys.stderr)
        return None

    mount_root.mkdir(parents=True, exist_ok=True)
    mount_index = 0
    mount_errors: list[str] = []
    for line in devices.stdout.splitlines():
        fields = line.split()
        if len(fields) != 2 or fields[1] not in MEDIA_FILESYSTEMS:
            continue

        device, filesystem = fields
        mountpoint = mount_root / f"media-{mount_index}"
        mount_index += 1
        mountpoint.mkdir(parents=True, exist_ok=True)
        mounted = run(
            [
                "/usr/bin/mount",
                "-t",
                filesystem,
                "-o",
                "ro,nosuid,nodev",
                device,
                str(mountpoint),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        if mounted.returncode != 0:
            mount_errors.append(f"{device}: {mounted.stderr.strip()}")
            continue

        source = source_in([mountpoint])
        if source is not None:
            return source

        unmounted = run(
            ["/usr/bin/umount", str(mountpoint)],
            check=False,
            capture_output=True,
            text=True,
        )
        if unmounted.returncode != 0:
            raise RuntimeError(f"Could not unmount inspected live-media candidate {mountpoint}")

    if mount_errors:
        print(
            "Could not mount one or more live-media candidates: " + "; ".join(mount_errors),
            file=sys.stderr,
        )
    return None


def main(arguments: list[str]) -> int:
    source = source_in(mountpoints(arguments))
    if source is None and not arguments:
        source = mount_unmounted_media(Path("/run/kaos-installer"), subprocess.run)
    if source is None:
        return 1
    print(source)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
