#!/usr/bin/env python3

import shutil
import subprocess

import libcalamares


def run():
    root_mount_point = libcalamares.globalstorage.value("rootMountPoint")
    if not root_mount_point:
        return (
            "KAOS requires a mounted root partition",
            "Calamares did not provide a root mount point. Go back to partitioning, "
            "assign a partition to '/', and retry. The image was not unpacked.",
        )

    result = subprocess.run(
        [
            "/usr/bin/findmnt",
            "--noheadings",
            "--output",
            "SOURCE,FSTYPE,TARGET",
            "--target",
            root_mount_point,
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    fields = result.stdout.split()
    if result.returncode != 0 or len(fields) != 3:
        return (
            "KAOS root partition is not mounted",
            f"Could not identify a filesystem mounted at {root_mount_point}. "
            "Go back to partitioning, assign a partition to '/', and retry. "
            "The image was not unpacked.",
        )

    source, filesystem, target = fields
    if target != root_mount_point or not source.startswith("/dev/"):
        return (
            "KAOS root partition is not mounted on disk",
            f"Calamares would unpack to {root_mount_point}, backed by "
            f"{source} ({filesystem}) at {target}. Select and mount a disk "
            "partition at '/', then retry. The image was not unpacked.",
        )

    minimum_free_bytes = int(
        libcalamares.job.configuration.get("minimumFreeBytes", 7516192768)
    )
    available_bytes = shutil.disk_usage(root_mount_point).free
    if available_bytes < minimum_free_bytes:
        available_gib = available_bytes / 1024**3
        required_gib = minimum_free_bytes / 1024**3
        return (
            "KAOS root partition has insufficient free space",
            f"{root_mount_point} has {available_gib:.1f} GiB free; "
            f"at least {required_gib:.1f} GiB is required. Increase the root "
            "partition size before retrying. The image was not unpacked.",
        )

    return None
