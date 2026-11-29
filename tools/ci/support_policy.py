#!/usr/bin/env python3
"""Check the published KAOS support and rollout policy (Phase 4)."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

DEFAULT_POLICY = (
    Path(__file__).resolve().parents[2] / "docs" / "support" / "policy.json"
)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VALID_STATUSES = ("draft", "review", "published")


def policy_path(path: Path | str | None = None) -> Path:
    return Path(path or DEFAULT_POLICY)


def load(path: Path | str | None = None) -> dict[str, Any]:
    source = policy_path(path)
    if not source.is_file():
        raise FileNotFoundError(f"support policy not found: {source}")
    data = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("support policy top level must be an object")
    return data


def validate_document(document: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    for key in ("version", "product", "status", "baseline"):
        if not str(document.get(key, "")).strip():
            issues.append(f"missing {key}")

    status = str(document.get("status", ""))
    if status not in VALID_STATUSES:
        issues.append(f"invalid policy status: {status!r}")

    ready = document.get("release_ready")
    if not isinstance(ready, bool):
        issues.append("release_ready must be a boolean")

    deadline = str(document.get("esm_decision_deadline", ""))
    support_until = str(document.get("standard_support_until", ""))
    for name, value in (("esm_decision_deadline", deadline), ("standard_support_until", support_until)):
        if not DATE_RE.fullmatch(value):
            issues.append(f"{name} must use YYYY-MM-DD")
    if DATE_RE.fullmatch(deadline) and DATE_RE.fullmatch(support_until):
        if deadline >= support_until:
            issues.append("esm_decision_deadline must precede standard_support_until")

    if document.get("esm_assumed") is not False:
        issues.append("esm_assumed must be false until a new ADR is accepted")

    channels = document.get("update_channels")
    if not isinstance(channels, list) or not channels:
        issues.append("update_channels must be a non-empty array")

    for name in ("rollback", "uninstall", "backup", "telemetry"):
        if not isinstance(document.get(name), dict):
            issues.append(f"{name} must be an object")
    rollback = document.get("rollback") or {}
    uninstall = document.get("uninstall") or {}
    backup = document.get("backup") or {}
    telemetry = document.get("telemetry") or {}

    if rollback.get("supported") is not True or not str(rollback.get("method", "")).strip():
        issues.append("rollback must be supported and document a method")
    if uninstall.get("supported") is not True or not str(uninstall.get("method", "")).strip():
        issues.append("uninstall must be supported and document a method")
    if backup.get("user_data_outside_managed_root") is not True:
        issues.append("backup must keep user data outside the managed root")
    if telemetry.get("enabled_by_default") is not False:
        issues.append("telemetry must be disabled by default")

    contact = str(document.get("security_contact", "")).strip()
    if not contact:
        issues.append("missing security_contact")

    if ready:
        if status != "published":
            issues.append("release_ready requires status 'published'")
        if rollback.get("validated") is not True:
            issues.append("release_ready requires a validated rollback procedure")
        if uninstall.get("validated") is not True:
            issues.append("release_ready requires a validated uninstall procedure")
        if not contact or "configure" in contact.lower():
            issues.append("release_ready requires a real security_contact")
    elif status == "published":
        issues.append("status 'published' requires release_ready")
    return issues


def validate_file(path: Path | str | None = None) -> list[str]:
    try:
        return validate_document(load(path))
    except (OSError, ValueError, json.JSONDecodeError) as error:
        return [str(error)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the KAOS support policy")
    parser.add_argument("--path", help="path to policy.json")
    parser.add_argument("--json", action="store_true", help="emit a JSON report")
    args = parser.parse_args(argv)

    try:
        document = load(args.path)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"support policy error: {error}")
        return 1
    issues = validate_document(document)
    report = {
        "ok": not issues,
        "issues": issues,
        "status": document.get("status"),
        "release_ready": document.get("release_ready"),
        "support_until": document.get("standard_support_until"),
    }
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(
            f"Support policy: {report['status']}, release_ready={report['release_ready']}, "
            f"support until {report['support_until']}"
        )
        for issue in issues:
            print(f"  ERROR: {issue}")
    return 1 if issues else 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
