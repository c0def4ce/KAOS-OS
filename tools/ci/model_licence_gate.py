#!/usr/bin/env python3
"""ADR-0002 gate for bundled model weights.

Generic ``*.bin`` files are common in an Ubuntu rootfs (for example
``/usr/lib/udev/hwdb.bin``) and are not AI model weights. This helper only
treats recognised model-weight formats, or ``*.bin`` files inside a model
directory, as bundled weights.
"""

from __future__ import annotations

import sys
from pathlib import Path

MODEL_SUFFIXES = (".gguf", ".safetensors")
MODEL_DIR_NAMES = {"kaos", "models"}


def find_bundled_weights(root: Path) -> list[Path]:
    """Return model-weight files found under *root*, sorted by relative path."""
    found: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue

        name = path.name.lower()
        if name.endswith(MODEL_SUFFIXES):
            found.append(path)
            continue

        if not name.endswith(".bin"):
            continue

        parts = [part.lower() for part in path.relative_to(root).parts[:-1]]
        if "models" in parts and "kaos" in parts:
            found.append(path)
        elif parts and parts[-1] == "models":
            found.append(path)

    return sorted(found, key=lambda path: path.relative_to(root).as_posix())


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: model_licence_gate.py <rootfs-dir>", file=sys.stderr)
        return 2

    weights = find_bundled_weights(Path(argv[0]))
    if not weights:
        return 0

    print("ADR-0002: bundled model weights found:", file=sys.stderr)
    for path in weights[:20]:
        print(f"  {path}", file=sys.stderr)
    if len(weights) > 20:
        print(f"  ... and {len(weights) - 20} more", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
