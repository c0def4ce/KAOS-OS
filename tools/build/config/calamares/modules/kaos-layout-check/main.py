#!/usr/bin/env python3

import subprocess

import libcalamares


BIOS_BOOT_GUID = "21686148-6449-6e6f-744e-656564454649"
EFI_SYSTEM_GUID = "c12a7328-f81f-11d2-ba4b-00a0c93ec93b"
FAT_FILESYSTEMS = {"fat12", "fat16", "fat32", "vfat"}


class LayoutError(Exception):
    """The selected disk layout cannot safely boot the requested firmware."""


def _lsblk_rows(device, columns, include_children=False):
    command = [
        "/usr/bin/lsblk",
        "--noheadings",
        "--paths",
        "--output",
        columns,
    ]
    if not include_children:
        command.append("--nodeps")
    command.extend(["--", device])
    try:
        result = subprocess.run(
            command, check=False, capture_output=True, text=True
        )
    except OSError as error:
        raise LayoutError(f"Could not run lsblk: {error}") from error
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise LayoutError(
            f"Could not inspect {device} with lsblk"
            + (f": {detail}" if detail else ".")
        )
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def _lsblk_value(device, column):
    rows = _lsblk_rows(device, column)
    if len(rows) != 1:
        raise LayoutError(
            f"Could not read {column} for the selected device {device}."
        )
    return rows[0]


def _partition_device(partition, description):
    if not isinstance(partition, dict):
        raise LayoutError(f"Calamares did not provide the {description} partition.")
    device = partition.get("device")
    if not isinstance(device, str) or not device.startswith("/dev/"):
        raise LayoutError(
            f"Calamares did not identify a disk device for the {description} partition."
        )
    if _lsblk_value(device, "TYPE") != "part":
        raise LayoutError(
            f"The {description} target {device} is not a standard disk partition. "
            "LVM, RAID, and device-mapper layouts are not yet supported."
        )
    return device


def _disk_for_partition(device):
    parent = _lsblk_value(device, "PKNAME")
    if not parent:
        raise LayoutError(f"Could not identify the parent disk for {device}.")
    if not parent.startswith("/dev/"):
        parent = "/dev/" + parent.rsplit("/", 1)[-1]
    if _lsblk_value(parent, "TYPE") != "disk":
        raise LayoutError(f"The parent of {device} is not a whole disk.")
    return {
        "path": parent,
        "id": _lsblk_value(parent, "MAJ:MIN"),
        "table": _lsblk_value(parent, "PTTYPE").lower(),
    }


def _partition_details(device):
    if _lsblk_value(device, "TYPE") != "part":
        raise LayoutError(f"The selected device {device} is not a partition.")
    disk = _disk_for_partition(device)
    disk["partition_type"] = _lsblk_value(device, "PARTTYPE").lower().strip("{}")
    return disk


def _partition_for_mountpoint(partitions, mountpoint, description):
    matches = [
        partition
        for partition in partitions or []
        if isinstance(partition, dict)
        and partition.get("mountPoint") == mountpoint
    ]
    if len(matches) != 1:
        raise LayoutError(
            f"Assign exactly one disk partition to {mountpoint!r} "
            f"for the {description}."
        )
    return matches[0]


def _has_bios_boot_partition(disk_path, root_device):
    rows = _lsblk_rows(disk_path, "PATH,TYPE", include_children=True)
    found = False
    for row in rows:
        fields = row.split()
        if len(fields) != 2:
            raise LayoutError(f"Could not parse the partition list for {disk_path}.")
        device, device_type = fields
        if device_type == "part" and device != root_device:
            partition_type = _lsblk_value(device, "PARTTYPE").lower().strip("{}")
            if partition_type == BIOS_BOOT_GUID:
                found = True
    return found


def validate_layout(firmware_type, partitions, efi_system_partition, boot_loader):
    if firmware_type not in ("bios", "efi"):
        raise LayoutError(
            f"Calamares reported an unknown firmware type: {firmware_type!r}."
        )

    root = _partition_for_mountpoint(partitions, "/", "the system root")
    root_device = _partition_device(root, "root")
    root_disk = _disk_for_partition(root_device)
    if root_disk["table"] not in ("gpt", "dos", "msdos"):
        raise LayoutError(
            f"The root disk uses an unsupported partition table "
            f"({root_disk['table'] or 'unknown'}). Use GPT or MBR."
        )

    if firmware_type == "bios":
        if not isinstance(boot_loader, dict):
            raise LayoutError(
                "Calamares has no BIOS bootloader target selected. "
                "Select the whole disk that contains '/'."
            )
        target = boot_loader.get("installPath")
        if not isinstance(target, str) or not target.startswith("/dev/"):
            raise LayoutError(
                "Calamares has no whole-disk BIOS bootloader target selected."
            )
        if _lsblk_value(target, "TYPE") != "disk":
            raise LayoutError(
                f"The BIOS bootloader target {target} is not a whole disk. "
                "Select the disk, not a partition."
            )
        if _lsblk_value(target, "MAJ:MIN") != root_disk["id"]:
            raise LayoutError(
                "The BIOS bootloader target is not the disk containing '/'. "
                "Select the same disk for the bootloader and system root."
            )
        if root_disk["table"] == "gpt" and not _has_bios_boot_partition(
            root_disk["path"], root_device
        ):
            raise LayoutError(
                "Legacy BIOS boot on GPT requires a separate BIOS Boot "
                "Partition (bios_grub) on the same disk."
            )
        return None

    if not isinstance(efi_system_partition, str) or not efi_system_partition.startswith("/"):
        raise LayoutError("Calamares did not identify the EFI System Partition mount point.")
    efi = _partition_for_mountpoint(
        partitions, efi_system_partition, "UEFI boot"
    )
    efi_device = _partition_device(efi, "EFI System")
    if str(efi.get("fs", "")).lower() not in FAT_FILESYSTEMS:
        raise LayoutError(
            f"The EFI System Partition {efi_device} must use a FAT filesystem."
        )
    efi_disk = _partition_details(efi_device)
    if efi_disk["id"] != root_disk["id"]:
        raise LayoutError(
            "The EFI System Partition and '/' are on different disks. "
            "Place both on the same disk for this installer."
        )
    if root_disk["table"] == "gpt":
        valid_esp = efi_disk["partition_type"] == EFI_SYSTEM_GUID
    else:
        valid_esp = efi_disk["partition_type"] in ("0xef", "ef")
    if not valid_esp:
        expected = "EFI System Partition type" if root_disk["table"] == "gpt" else "MBR type 0xEF"
        raise LayoutError(
            f"{efi_device} is not marked as an {expected}."
        )
    return None


def run():
    try:
        validate_layout(
            libcalamares.globalstorage.value("firmwareType"),
            libcalamares.globalstorage.value("partitions"),
            libcalamares.globalstorage.value("efiSystemPartition"),
            libcalamares.globalstorage.value("bootLoader"),
        )
    except LayoutError as error:
        return (
            "KAOS installation layout is unsafe or unsupported",
            f"{error}\n\nThe layout check stops before mounting the target or "
            "unpacking the image. It does not repair or change partitions; "
            "Calamares may already have applied partition changes confirmed "
            "in the previous step. Review the disk before retrying.",
        )
    return None
