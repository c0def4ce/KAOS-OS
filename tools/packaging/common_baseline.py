#!/usr/bin/env python3
"""Render the shared signed package baseline plan for one KAOS adapter."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kaos.packaging.baseline import BaselineError, manifest_path, plan  # noqa: E402


def write_lines(target: Path, lines: list[str]) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter", required=True, choices=("wsl", "native"))
    parser.add_argument("--baseline", help="override the common baseline manifest path")
    parser.add_argument("--manifest-copy", help="write the validated manifest here")
    parser.add_argument("--upstream-list", help="write upstream package names here")
    parser.add_argument("--kaos-list", help="write KAOS package names here")
    parser.add_argument("--json", action="store_true", help="print the plan as JSON")
    args = parser.parse_args(argv)

    try:
        source = manifest_path(args.baseline)
        result = plan(args.adapter, source)
    except BaselineError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    if args.manifest_copy:
        destination = Path(args.manifest_copy)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    if args.upstream_list:
        write_lines(Path(args.upstream_list), result["upstream_packages"])
    if args.kaos_list:
        write_lines(Path(args.kaos_list), result["kaos_packages"])

    if args.json or not (args.manifest_copy or args.upstream_list or args.kaos_list):
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(
            f"common baseline {result['version']} ({args.adapter}): "
            f"{len(result['upstream_packages'])} upstream, "
            f"{len(result['kaos_packages'])} KAOS packages"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
