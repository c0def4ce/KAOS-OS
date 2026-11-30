#!/usr/bin/env python3
"""Check the KAOS release-gate audit and block premature publication."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CHECKLIST = ROOT / "docs" / "release" / "checklist.json"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.ci.support_policy import (  # noqa: E402
    load as load_policy,
    validate_document as validate_policy,
)
from tools.ci.validation_matrix import (  # noqa: E402
    load as load_matrix,
    summary as matrix_summary,
    validate_document as validate_matrix_document,
)
from tools.ci.local_artifacts import (  # noqa: E402
    inspect_document as inspect_local_artifacts,
    load as load_local_artifacts,
)

VALID_CHECKLIST_STATUSES = ("blocked", "ready", "published")
VALID_CHECK_STATUSES = ("validated", "partial", "planned")
VALID_BLOCKER_STATUSES = ("open", "mitigated", "closed")
REPORT_ONLY_DIRS = ("issues", "test-results")


def checklist_path(path: Path | str | None = None) -> Path:
    return Path(path or DEFAULT_CHECKLIST)


def load(path: Path | str | None = None) -> dict[str, Any]:
    source = checklist_path(path)
    if not source.is_file():
        raise FileNotFoundError(f"release checklist not found: {source}")
    data = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("release checklist top level must be an object")
    return data


def _safe_target(root: Path, relative: str) -> Path | None:
    target = (root / relative).resolve()
    root = root.resolve()
    if target != root and root not in target.parents:
        return None
    return target


def checksum_matches(raw: bytes, expected: str) -> bool:
    """Compare a file against a checksum in any canonical line-ending form."""
    digests = {
        hashlib.sha256(raw).hexdigest(),
        hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest(),
        hashlib.sha256(raw.replace(b"\n", b"\r\n")).hexdigest(),
    }
    return str(expected).lower() in digests


def summary_text(document: dict[str, Any]) -> str:
    counts = matrix_summary(document)
    return (
        f"{counts['total']} cases, {counts['validated']} validated, "
        f"{counts['partial']} partial, {counts['planned']} planned"
    )


def validate_document(
    document: dict[str, Any],
    root: Path | str | None = None,
    require_local_artifacts: bool = True,
) -> list[str]:
    root = Path(root or ROOT)
    issues: list[str] = []

    if str(document.get("version", "")) != "1.0":
        issues.append("release checklist version must be '1.0'")
    status = str(document.get("status", ""))
    if status not in VALID_CHECKLIST_STATUSES:
        issues.append(f"invalid checklist status: {status!r}")
    ready = document.get("release_ready")
    if not isinstance(ready, bool):
        issues.append("release_ready must be a boolean")

    checks = document.get("required_checks")
    if not isinstance(checks, list) or not checks:
        issues.append("required_checks must be a non-empty array")
        checks = []
    seen_checks: set[str] = set()
    for index, check in enumerate(checks):
        label = f"required_checks[{index}]"
        if not isinstance(check, dict):
            issues.append(f"{label} must be an object")
            continue
        check_id = str(check.get("id", "")).strip()
        if not check_id or check_id in seen_checks:
            issues.append(f"{label}: missing or duplicate id {check_id!r}")
        seen_checks.add(check_id)
        check_status = str(check.get("status", ""))
        if check_status not in VALID_CHECK_STATUSES:
            issues.append(f"{check_id}: invalid check status {check_status!r}")
        if not str(check.get("evidence", "")).strip():
            issues.append(f"{check_id}: evidence is required")

    blockers = document.get("blockers")
    if not isinstance(blockers, list):
        issues.append("blockers must be an array")
        blockers = []
    seen_blockers: set[str] = set()
    open_count = 0
    for index, blocker in enumerate(blockers):
        label = f"blockers[{index}]"
        if not isinstance(blocker, dict):
            issues.append(f"{label} must be an object")
            continue
        blocker_id = str(blocker.get("id", "")).strip()
        if not blocker_id or blocker_id in seen_blockers:
            issues.append(f"{label}: missing or duplicate id {blocker_id!r}")
        seen_blockers.add(blocker_id)
        blocker_status = str(blocker.get("status", ""))
        if blocker_status not in VALID_BLOCKER_STATUSES:
            issues.append(f"{blocker_id}: invalid blocker status {blocker_status!r}")
        if not str(blocker.get("detail", "")).strip():
            issues.append(f"{blocker_id}: detail is required")
        if blocker_status == "open":
            open_count += 1

    if open_count and ready:
        issues.append(f"{open_count} open blocker(s) forbid release_ready=true")
    if open_count and status in ("ready", "published"):
        issues.append(f"{open_count} open blocker(s) forbid status {status!r}")
    if not open_count and status == "blocked":
        issues.append("all blockers are closed but the checklist is still blocked")

    evidence = document.get("evidence")
    if not isinstance(evidence, dict) or not evidence:
        issues.append("evidence must be a non-empty object")
        evidence = {}
    future_root = (root / ".future_features").resolve()
    report_roots = [(root / name).resolve() for name in REPORT_ONLY_DIRS]
    dist_root = (root / "dist").resolve()
    for name, relative in evidence.items():
        target = _safe_target(root, str(relative))
        if target is not None and (
            target == future_root or future_root in target.parents
        ):
            issues.append(
                f"evidence {name}: .future_features notes are provenance only, not release evidence"
            )
            continue
        if target is not None and any(
            target == report_root or report_root in target.parents
            for report_root in report_roots
        ):
            issues.append(
                f"evidence {name}: uploaded diagnostic reports and test results are not release evidence"
            )
            continue
        if target is not None and (
            target == dist_root or dist_root in target.parents
        ):
            issues.append(
                f"evidence {name}: local-only dist artifacts are not release evidence"
            )
            continue
        if target is None or not target.is_file():
            issues.append(f"evidence {name}: missing or unsafe path {relative!r}")

    checksums = document.get("artifact_checksums")
    if not isinstance(checksums, dict) or not checksums:
        issues.append("artifact_checksums must be a non-empty object")
        checksums = {}
    for relative, expected in checksums.items():
        target = _safe_target(root, str(relative))
        if target is not None and (
            target == future_root or future_root in target.parents
        ):
            issues.append(
                f"checksum {relative}: .future_features notes are provenance only, not release evidence"
            )
            continue
        if target is not None and any(
            target == report_root or report_root in target.parents
            for report_root in report_roots
        ):
            issues.append(
                f"checksum {relative}: uploaded diagnostic reports and test results are not release evidence"
            )
            continue
        if target is not None and (
            target == dist_root or dist_root in target.parents
        ):
            issues.append(
                f"checksum {relative}: local-only dist artifacts are not release evidence"
            )
            continue
        if target is None or not target.is_file():
            issues.append(f"checksum {relative}: missing or unsafe path")
            continue
        raw = target.read_bytes()
        # Git normalizes line endings on some hosts. Compare the canonical
        # representations so a clean checkout and a working tree can both be
        # verified without storing platform-specific checksums.
        if not checksum_matches(raw, str(expected)):
            actual = hashlib.sha256(raw).hexdigest()
            issues.append(f"checksum {relative}: expected {expected}, got {actual}")

    stability = document.get("stability")
    if not isinstance(stability, dict):
        issues.append("stability must be an object")
        stability = {}
    for name in ("local_poc", "public_rollout", "unit_tests", "ci", "diff", "validation_matrix"):
        if not str(stability.get(name, "")).strip():
            issues.append(f"stability.{name} is required")
    if stability.get("local_poc") != "stable":
        issues.append("stability.local_poc must be 'stable' for this milestone")
    if stability.get("public_rollout") != "blocked" and not ready:
        issues.append("stability.public_rollout must be 'blocked' while release_ready is false")

    try:
        matrix = load_matrix(root / "docs" / "validation" / "matrix.json")
        expected_summary = summary_text(matrix)
        if stability.get("validation_matrix") != expected_summary:
            issues.append(
                "stability.validation_matrix does not match matrix.json: "
                f"expected {expected_summary}"
            )
        issues.extend(f"matrix: {item}" for item in validate_matrix_document(matrix))
    except (OSError, ValueError, json.JSONDecodeError) as error:
        issues.append(f"cannot check validation matrix: {error}")

    try:
        policy = load_policy(root / "docs" / "support" / "policy.json")
        if policy.get("release_ready") is not ready:
            issues.append("release checklist and support policy disagree on release_ready")
        if ready:
            issues.extend(f"policy: {item}" for item in validate_policy(policy))
    except (OSError, ValueError, json.JSONDecodeError) as error:
        issues.append(f"cannot check support policy: {error}")

    try:
        local_artifacts = load_local_artifacts(
            root / "docs" / "release" / "local-artifacts.json"
        )
        artifact_issues, _ = inspect_local_artifacts(
            local_artifacts, root, require_present=ready and require_local_artifacts
        )
        issues.extend(f"local artifact: {item}" for item in artifact_issues)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        issues.append(f"cannot check local artifacts: {error}")

    return issues


def validate_file(
    path: Path | str | None = None,
    root: Path | str | None = None,
    require_local_artifacts: bool = True,
) -> list[str]:
    try:
        return validate_document(
            load(path), root, require_local_artifacts=require_local_artifacts
        )
    except (OSError, ValueError, json.JSONDecodeError) as error:
        return [str(error)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the KAOS release gate")
    parser.add_argument("--path", help="path to checklist.json")
    parser.add_argument("--json", action="store_true", help="emit a JSON report")
    args = parser.parse_args(argv)

    try:
        document = load(args.path)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"release gate error: {error}")
        return 1
    issues = validate_document(document)
    report = {
        "ok": not issues,
        "issues": issues,
        "status": document.get("status"),
        "release_ready": document.get("release_ready"),
        "open_blockers": [
            item.get("id")
            for item in document.get("blockers", [])
            if isinstance(item, dict) and item.get("status") == "open"
        ],
    }
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(
            f"Release gate: {report['status']}, "
            f"release_ready={report['release_ready']}, "
            f"open blockers={len(report['open_blockers'])}"
        )
        for issue in issues:
            print(f"  ERROR: {issue}")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
