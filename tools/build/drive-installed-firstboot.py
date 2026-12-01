#!/usr/bin/env python3
"""Drive first boot of an installed KAOS disk under QEMU TCG.

Boots the disk twice. The first boot answers the upstream systemd-firstboot
prompts and the KAOS user prompt over a QEMU pipe serial console, then waits for
the completion marker and a login prompt. The second boot must skip first-boot
setup. Test passwords are generated per run, are never printed and are never
written to disk.

Usage: drive-installed-firstboot.py <disk.raw> <ovmf.fd> <work-dir> [timeout-s]
Writes <work-dir>/first-boot.log and <work-dir>/second-boot.log and prints a
JSON summary without any secret material.
"""

from __future__ import annotations

import json
import os
import secrets
import select
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

USER_NAME = "kaostest"

PROMPTS = (
    ("Please enter the new hostname", "kaos-test"),
    ("Please enter the new system locale name or number", ""),
    ("Please enter the new system message locale name or number", ""),
    ("Please enter the new timezone name or number", "UTC"),
    ("Please enter the new keymap name or number", ""),
    ("Please enter the new root shell", ""),
    ("Please enter the new root password (empty to skip)", ""),
    ("Please enter the new root password again", ""),
    ("Enter a user name:", USER_NAME),
)


def ordered_markers(transcript: str, markers: tuple[str, ...]) -> list[str]:
    """Return the markers found in order; each must appear after the previous one."""

    found: list[str] = []
    position = 0
    for marker in markers:
        index = transcript.find(marker, position)
        if index < 0:
            break
        found.append(marker)
        position = index + len(marker)
    return found


def qemu_command(disk: Path, ovmf: Path) -> list[str]:
    return [
        "qemu-system-x86_64",
        "-machine", "pc,accel=tcg",
        "-m", "2048",
        "-smp", "2",
        "-bios", str(ovmf),
        "-drive", f"file={disk},format=raw",
        "-display", "none",
        "-monitor", "none",
        "-serial", "stdio",
        "-no-reboot",
    ]


def run_boot(
    name: str,
    disk: Path,
    ovmf: Path,
    work: Path,
    timeout: float,
    answer: bool,
    done_markers: tuple[str, ...],
) -> dict:
    log_path = work / f"{name}.log"
    command = qemu_command(disk, ovmf)
    process = subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    deadline = time.monotonic() + timeout
    transcript = ""
    answered: set[str] = set()
    seen_done: list[str] = []
    try:
        with log_path.open("w", encoding="utf-8", errors="replace") as log:
            while time.monotonic() < deadline:
                ready, _, _ = select.select([process.stdout], [], [], 1.0)
                if ready:
                    try:
                        chunk = os.read(process.stdout.fileno(), 4096)
                    except (OSError, ValueError):
                        chunk = b""
                    if not chunk:
                        if process.poll() is not None:
                            break
                        continue
                    text = chunk.decode("utf-8", errors="replace")
                    log.write(text)
                    log.flush()
                    transcript += text
                if answer and process.stdin:
                    for prompt, value in PROMPTS:
                        if prompt in answered or prompt not in transcript:
                            continue
                        answered.add(prompt)
                        process.stdin.write((value + "\n").encode("utf-8"))
                        process.stdin.flush()
                        break
                    kaos_prompt = "Enter a password for"
                    if kaos_prompt in transcript and "password" not in answered:
                        answered.add("password")
                        password = secrets.token_urlsafe(12)
                        process.stdin.write((password + "\n").encode("utf-8"))
                        process.stdin.flush()
                        process.stdin.write((password + "\n").encode("utf-8"))
                        process.stdin.flush()
                        del password
                seen_done = ordered_markers(transcript, done_markers)
                if len(seen_done) == len(done_markers):
                    break
    finally:
        if process.poll() is None:
            process.send_signal(signal.SIGTERM)
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
    return {
        "boot": name,
        "answered_prompts": sorted(answered),
        "markers_seen": seen_done,
        "markers_expected": list(done_markers),
        "log": str(log_path),
        "passed": len(seen_done) == len(done_markers),
    }


def main(argv: list[str]) -> int:
    if len(argv) < 4:
        print(__doc__, file=sys.stderr)
        return 2
    disk, ovmf, work = Path(argv[1]), Path(argv[2]), Path(argv[3])
    timeout = float(argv[4]) if len(argv) > 4 else 900.0
    work.mkdir(parents=True, exist_ok=True)
    if shutil.which("qemu-system-x86_64") is None:
        print("ERROR: qemu-system-x86_64 is missing", file=sys.stderr)
        return 2

    first = run_boot(
        "first-boot",
        disk,
        ovmf,
        work,
        timeout,
        answer=True,
        done_markers=("KAOS_FIRSTBOOT=complete", "login:"),
    )
    second = run_boot(
        "second-boot",
        disk,
        ovmf,
        work,
        timeout,
        answer=False,
        done_markers=("login:",),
    )
    rerun = "KAOS_FIRSTBOOT=started" in (work / "second-boot.log").read_text(
        encoding="utf-8", errors="replace"
    )
    second["setup_ran_again"] = rerun
    second["passed"] = second["passed"] and not rerun
    summary = {"first": first, "second": second}
    (work / "first-boot-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))
    return 0 if first["passed"] and second["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
