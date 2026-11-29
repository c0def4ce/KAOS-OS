#!/usr/bin/env python3
"""Load and check the KAOS validation matrix (Phase 4)."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

DEFAULT_MATRIX = (
    Path(__file__).resolve().parents[2] / "docs" / "validation" / "matrix.json"
)
REQUIRED_DIMENSIONS = (
    "Windows",
    "WSL",
    "Networking",
    "GPU",
    "Targets",
    "Desktop",
    "AI",
    "Filesystems",
    "Updates",
)
VALID_STATUSES = ("validated", "partial", "planned")
ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def matrix_path(path: Path | str | None = None) -> Path:
    return Path(path or DEFAULT_MATRIX)


def load(path: Path | str | None = None) -> dict[str, Any]:
    source = matrix_path(path)
    if not source.is_file():
        raise FileNotFoundError(f"validation matrix not found: {source}")
    data = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("validation matrix top level must be an object")
    return data


def validate_document(document: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    if not str(document.get("version", "")):
        issues.append("missing matrix version")
    if not str(document.get("profile", "")):
        issues.append("missing matrix profile")
    host = document.get("host")
    if not isinstance(host, dict) or not host:
        issues.append("matrix host facts must be a non-empty object")
    statuses = document.get("statuses")
    if not isinstance(statuses, dict) or not set(VALID_STATUSES) <= set(statuses):
        issues.append("matrix must define validated, partial and planned statuses")

    cases = document.get("cases")
    if not isinstance(cases, list) or not cases:
        issues.append("matrix cases must be a non-empty array")
        return issues

    seen: set[str] = set()
    dimensions: set[str] = set()
    for index, case in enumerate(cases):
        label = f"cases[{index}]"
        if not isinstance(case, dict):
            issues.append(f"{label} must be an object")
            continue
        case_id = str(case.get("id", ""))
        if not ID_RE.fullmatch(case_id):
            issues.append(f"{label}: invalid id {case_id!r}")
        elif case_id in seen:
            issues.append(f"duplicate case id: {case_id}")
        seen.add(case_id)

        dimension = str(case.get("dimension", ""))
        dimensions.add(dimension)
        if dimension not in REQUIRED_DIMENSIONS:
            issues.append(f"{case_id}: unknown dimension {dimension!r}")
        if not str(case.get("case", "")).strip():
            issues.append(f"{case_id}: missing case description")

        status = str(case.get("status", ""))
        if status not in VALID_STATUSES:
            issues.append(f"{case_id}: invalid status {status!r}")
        evidence = str(case.get("evidence", "")).strip()
        if status in ("validated", "partial") and not evidence:
            issues.append(f"{case_id}: {status} case requires evidence")

    for dimension in REQUIRED_DIMENSIONS:
        if dimension not in dimensions:
            issues.append(f"matrix has no case for dimension {dimension!r}")
    return issues


def validate_file(path: Path | str | None = None) -> list[str]:
    try:
        return validate_document(load(path))
    except (OSError, ValueError, json.JSONDecodeError) as error:
        return [str(error)]


def summary(document: dict[str, Any]) -> dict[str, int]:
    counts = {status: 0 for status in VALID_STATUSES}
    for case in document.get("cases", []):
        status = str(case.get("status", ""))
        if status in counts:
            counts[status] += 1
    counts["total"] = sum(counts.values())
    return counts


def blockers(document: dict[str, Any]) -> list[str]:
    return [
        str(case.get("id", ""))
        for case in document.get("cases", [])
        if case.get("status") != "validated"
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the KAOS validation matrix")
    parser.add_argument("--path", help="path to matrix.json")
    parser.add_argument("--json", action="store_true", help="emit a JSON report")
    args = parser.parse_args(argv)

    try:
        document = load(args.path)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"validation matrix error: {error}")
        return 1
    issues = validate_document(document)
    report = {
        "ok": not issues,
        "issues": issues,
        "summary": summary(document),
        "open_cases": blockers(document),
    }
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        counts = report["summary"]
        print(
            f"Validation matrix: {counts['total']} cases, "
            f"{counts['validated']} validated, {counts['partial']} partial, "
            f"{counts['planned']} planned"
        )
        for issue in issues:
            print(f"  ERROR: {issue}")
        print(f"Open cases: {', '.join(report['open_cases']) or 'none'}")
    return 1 if issues else 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
