#!/usr/bin/env python3
"""Check the single GitHub Pages deployment workflow for the KAOS website."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_WORKFLOW = (
    ROOT / ".github" / "workflows" / "jekyll-gh-pages.yml"
)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def workflow_path(path: Path | str | None = None) -> Path:
    return Path(path or DEFAULT_WORKFLOW)


def load(path: Path | str | None = None) -> dict[str, Any]:
    source = workflow_path(path)
    if not source.is_file():
        raise FileNotFoundError(f"Pages workflow not found: {source}")
    try:
        import yaml
    except ImportError as error:
        raise RuntimeError("PyYAML is required to check the Pages workflow") from error
    # BaseLoader keeps YAML 1.1 keys such as 'on' as literal strings.
    document = yaml.load(source.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    if not isinstance(document, dict):
        raise ValueError("Pages workflow top level must be a mapping")
    return document


def validate_document(document: dict[str, Any]) -> list[str]:
    issues: list[str] = []

    triggers = document.get("on")
    if not isinstance(triggers, dict):
        issues.append("on: must be a mapping")
    else:
        push = triggers.get("push")
        if not isinstance(push, dict):
            issues.append("on.push: must be a mapping")
        else:
            branches = push.get("branches")
            if not isinstance(branches, list) or "main" not in branches:
                issues.append("on.push.branches must include 'main'")
        if "workflow_dispatch" not in triggers:
            issues.append("on.workflow_dispatch should be available for manual runs")
        for unsafe in ("pull_request_target", "schedule"):
            if unsafe in triggers:
                issues.append(f"on.{unsafe} is not expected for this workflow")

    permissions = document.get("permissions")
    if not isinstance(permissions, dict):
        issues.append("permissions: must be a mapping")
    else:
        expected = {"contents": "read", "pages": "write", "id-token": "write"}
        for name, value in expected.items():
            if permissions.get(name) != value:
                issues.append(f"permissions.{name} must be '{value}'")

    jobs = document.get("jobs")
    if not isinstance(jobs, dict):
        issues.append("jobs: must be a mapping")
        return issues
    build = jobs.get("build")
    deploy = jobs.get("deploy")
    if not isinstance(build, dict) or not isinstance(deploy, dict):
        issues.append("jobs.build and jobs.deploy are required")
        return issues

    if deploy.get("needs") != "build":
        issues.append("jobs.deploy.needs must be 'build'")
    environment = deploy.get("environment")
    if not isinstance(environment, dict) or environment.get("name") != "github-pages":
        issues.append("jobs.deploy.environment.name must be 'github-pages'")

    steps = build.get("steps")
    if not isinstance(steps, list):
        issues.append("jobs.build.steps must be a list")
    else:
        uses = [step.get("uses", "") for step in steps if isinstance(step, dict)]
        for action in (
            "actions/checkout@v4",
            "actions/configure-pages@v5",
            "actions/jekyll-build-pages@v1",
            "actions/upload-pages-artifact@v3",
        ):
            if action not in uses:
                issues.append(f"jobs.build must use {action}")
        jekyll = next(
            (
                step
                for step in steps
                if isinstance(step, dict)
                and step.get("uses") == "actions/jekyll-build-pages@v1"
            ),
            None,
        )
        if jekyll is not None:
            with_block = jekyll.get("with")
            if not isinstance(with_block, dict) or with_block.get("source") != "./web":
                issues.append("jekyll-build-pages source must be './web'")
            if not isinstance(with_block, dict) or with_block.get("destination") != "./_site":
                issues.append("jekyll-build-pages destination must be './_site'")

    deploy_steps = deploy.get("steps")
    if not isinstance(deploy_steps, list) or not any(
        isinstance(step, dict)
        and step.get("uses") == "actions/deploy-pages@v5"
        for step in deploy_steps
    ):
        issues.append("jobs.deploy must use actions/deploy-pages@v5")

    return issues


def validate_file(path: Path | str | None = None) -> list[str]:
    try:
        return validate_document(load(path))
    except (OSError, ValueError, RuntimeError) as error:
        return [str(error)]


def validate_workflow_set(root: Path | str | None = None) -> list[str]:
    """Exactly one workflow may deploy Pages, or deployments will race."""
    base = Path(root or ROOT) / ".github" / "workflows"
    if not base.is_dir():
        return [f"missing workflow directory: {base}"]
    deployers = [
        path
        for path in sorted(base.glob("*.y*ml"))
        if "actions/deploy-pages@" in path.read_text(encoding="utf-8")
    ]
    issues: list[str] = []
    expected = base / "jekyll-gh-pages.yml"
    if deployers != [expected]:
        issues.append(
            "expected exactly one Pages deployer, "
            + expected.name
            + f"; found {[path.name for path in deployers]}"
        )
    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the KAOS Pages workflow")
    parser.add_argument("--path", help="path to jekyll-gh-pages.yml")
    parser.add_argument("--json", action="store_true", help="emit a JSON report")
    args = parser.parse_args(argv)
    issues = validate_file(args.path)
    if args.path is None:
        issues.extend(validate_workflow_set())
    if args.json:
        import json

        print(json.dumps({"ok": not issues, "issues": issues}, indent=2))
    else:
        print(f"Pages workflow: {'OK' if not issues else 'FAILED'}")
        for issue in issues:
            print(f"  ERROR: {issue}")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
