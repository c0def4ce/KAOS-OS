#!/usr/bin/env python3
"""Collect read-only Calamares, disk-space, and kernel error diagnostics."""

from pathlib import Path
import re
import subprocess
import sys


PATTERN = re.compile(
    r"rsync|No space left|Input/output error|unpackfs|filesystem\.squashfs",
    re.IGNORECASE,
)
KERNEL_PATTERN = re.compile(
    r"I/O error|Buffer I/O|EXT4-fs error|reset|disconnect|error",
    re.IGNORECASE,
)


def run_command(args):
    try:
        result = subprocess.run(
            args,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
    except FileNotFoundError:
        return 127, f"Command not found: {args[0]}"
    return result.returncode, result.stdout.strip()


def collect():
    sections = []

    def add(title, text):
        sections.append(f"=== {title} ===\n{text or '(no matching output)'}")

    sudo_code, sudo_output = run_command(["sudo", "-v"])
    if sudo_code:
        add("Privilege check", sudo_output or "sudo authorization failed")

    roots = [
        "/root/.cache/Calamares",
        "/home/kaos/.cache",
        "/var/log",
        "/tmp",
    ]
    code, output = run_command(
        ["sudo", "find", *roots, "-maxdepth", "3", "-type", "f",
         "-iname", "*calamares*", "-print"]
    )
    log_files = [line for line in output.splitlines() if line.startswith("/")]
    add("Calamares log files", output if code == 0 else output)

    if log_files:
        _, output = run_command(
            ["sudo", "grep", "-niE", "-C", "2", PATTERN.pattern, *log_files]
        )
        matches = [line for line in output.splitlines() if line.strip()]
        add("Rsync / unpackfs errors", "\n".join(matches[-50:]))
    else:
        add("Rsync / unpackfs errors", "No Calamares log files were found.")

    _, output = run_command(
        ["lsblk", "-o", "NAME,SIZE,FSTYPE,MOUNTPOINT,MODEL"]
    )
    add("Disk sizes and filesystems", output)

    _, output = run_command(["df", "-hT"])
    add("Mounted filesystem space", output)

    network_checks = [
        ("NetworkManager devices", ["nmcli", "device", "status"]),
        ("IP addresses", ["ip", "-brief", "address"]),
        ("IP routes", ["ip", "route"]),
        ("Wi-Fi radio", ["nmcli", "radio", "all"]),
        ("NetworkManager service", ["systemctl", "is-active", "NetworkManager"]),
    ]
    for title, command in network_checks:
        _, output = run_command(command)
        add(title, output)

    _, output = run_command(
        ["sudo", "journalctl", "-b", "-u", "NetworkManager", "--no-pager", "-n", "80"]
    )
    add("NetworkManager log", "\n".join(output.splitlines()[-40:]))

    _, output = run_command(
        ["sudo", "du", "-akx", "--max-depth=2", "/tmp"]
    )
    sizes = []
    for line in output.splitlines():
        fields = line.split("\t", 1)
        if len(fields) == 2 and fields[0].isdigit():
            sizes.append((int(fields[0]), fields[1]))
    largest = sorted(sizes, reverse=True)[:20]
    add(
        "Largest /tmp entries (KiB)",
        "\n".join(f"{size}\t{path}" for size, path in largest),
    )

    _, output = run_command(
        ["sudo", "journalctl", "-b", "-k", "--no-pager", "-n", "200"]
    )
    kernel_errors = [
        line for line in output.splitlines() if KERNEL_PATTERN.search(line)
    ]
    add("Kernel disk errors", "\n".join(kernel_errors[-20:]))

    return "\n\n".join(sections)


def main():
    report = collect()
    destination = Path.home() / "Downloads" / "kaos-install-diagnostics.txt"
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(report + "\n", encoding="utf-8")
    except OSError as error:
        print(f"Could not save report: {error}", file=sys.stderr)
        print(report)
        return 1

    print(report)
    print(f"\nSaved report to: {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
