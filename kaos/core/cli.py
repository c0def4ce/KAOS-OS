"""The `kaos` command-line client."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import asdict
from pathlib import Path
from typing import Any

from kaos.connect.shared_dirs import SharedDirectoryManager
from kaos.core.config import KAOSConfig, config_path, load_config, save_config
from kaos.platform import detect_adapter, kernel_release, read_os_release


class CLIError(Exception):
    pass


def api_request(base: str, method: str, path: str, body: Any = None) -> Any:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(
        base.rstrip("/") + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=2) as response:
            raw = response.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as error:
        raw = error.read()
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            payload = {"message": raw.decode(errors="ignore")}
        raise CLIError(
            f"HTTP {error.code}: {payload.get('code', '')} {payload.get('message', '')}".strip()
        ) from error
    except OSError as error:
        raise CLIError(f"Platform API unreachable at {base}: {error}") from error


def cmd_status(args: argparse.Namespace) -> int:
    try:
        capabilities = api_request(args.api_url, "GET", "/v0/capabilities")
        info = api_request(args.api_url, "GET", "/v0/system/info")
        gpu = api_request(args.api_url, "GET", "/v0/gpu")
        adapter = capabilities["adapter"]
        print(f"Adapter: {adapter['kind']} (id={adapter['id']})")
        print(f"API version: {capabilities['api_version']}")
        print(f"OS: Ubuntu {info['os_release']} / kernel {info['kernel_release']}")
        print(f"GPU: {gpu['backend']}, supported={gpu['supported']}")
        print(f"Domains: {', '.join(capabilities['domains'])}")
        return 0
    except CLIError as error:
        print(f"Platform API unavailable ({error}); showing local probe")
        override = os.environ.get("KAOS_ADAPTER", "")
        print(f"Adapter: {override or detect_adapter()} (local detection)")
        print(f"OS: Ubuntu {read_os_release() or 'unknown'} / kernel {kernel_release()}")
        print("Start the API with: python3 -m kaos.platform_api.server")
        return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    doctor = Path(__file__).resolve().parents[2] / "tools" / "doctor" / "kaos_doctor.py"
    if not doctor.exists():
        raise CLIError(f"doctor script not found: {doctor}")
    return subprocess.run([sys.executable, str(doctor)] + args.doctor_args, check=False).returncode


def cmd_log(args: argparse.Namespace) -> int:
    from kaos.core import log_report

    try:
        report_args = log_report.parse_log_args(list(getattr(args, "log_args", None) or []))
        report = log_report.collect_report(args.api_url)
        destination = log_report.write_report(report, report_args.output)
        print(f"Report written: {log_report.redact_path(destination)}")
        if not report_args.upload:
            print("Dry run: pass --upload to send the report to GitHub issues/.")
            return 0

        token = os.environ.get(log_report.TOKEN_ENV, "")
        if not token.strip():
            raise CLIError(
                f"{log_report.TOKEN_ENV} is required for --upload; set it in the environment"
            )
        repo = log_report.resolve_repo(report_args.repo)
        path = log_report.github_report_path(
            report_args.issues_dir, destination.name, report["generated_at"]
        )
        result = log_report.upload_report(
            report, repo, path, report_args.branch, token
        )
        content = result.get("content") or {}
        commit = result.get("commit") or {}
        uploaded = str(content.get("html_url") or f"{repo}@{path}")
        revision = str(commit.get("sha", "unknown"))
        print(f"Uploaded: {log_report.redact_text(uploaded)}")
        print(f"Commit: {log_report.redact_text(revision)}")
        return 0
    except log_report.ReportError as error:
        raise CLIError(log_report.redact_text(str(error))) from error


def cmd_service(args: argparse.Namespace) -> int:
    if args.action == "list":
        print(json.dumps(api_request(args.api_url, "GET", "/v0/services"), indent=2))
        return 0
    if args.action == "expose":
        if args.bind == "lan" and not args.confirm_lan:
            raise CLIError("LAN exposure requires --confirm-lan (loopback is the default)")
        payload = {
            "name": args.name,
            "port": args.port,
            "protocol": args.protocol,
            "bind": args.bind,
            "lifetime": args.lifetime,
        }
        print(json.dumps(api_request(args.api_url, "POST", "/v0/services/expose", payload), indent=2))
        return 0
    if args.action == "withdraw":
        api_request(args.api_url, "DELETE", f"/v0/services/{args.service_id}")
        print(f"Withdrawn {args.service_id}")
        return 0
    raise CLIError(f"unknown service action: {args.action}")


def cmd_connect(args: argparse.Namespace) -> int:
    config = load_config()
    manager = SharedDirectoryManager(config.shared_dirs_file or None)
    if args.connect_action == "path":
        payload = {"path": args.path, "direction": args.direction}
        result = api_request(args.api_url, "POST", "/v0/paths/translate", payload)
        print(f"{result['path']}  ({result['adapter_notes']})")
        return 0
    if args.connect_action == "dirs":
        if args.dirs_action == "list":
            for entry in manager.list():
                print(f"{entry.path}  owner={entry.owner}  case_sensitive={entry.case_sensitive}")
            return 0
        if args.dirs_action == "create":
            entry = manager.create(args.path, args.owner, not args.case_insensitive)
            print(f"Created managed directory: {entry.path} (owner={entry.owner})")
            return 0
        if args.dirs_action == "check":
            allowed = manager.check_write(args.path, getattr(args, "actor", None))
            print("write lock acquired" if allowed else "write blocked or unknown directory")
            return 0 if allowed else 1
        if args.dirs_action == "release":
            released = manager.release(args.path, getattr(args, "actor", None))
            print("lock released" if released else "no lock held")
            return 0
    raise CLIError(f"unknown connect action: {args.connect_action}")


def cmd_config(args: argparse.Namespace) -> int:
    config = load_config()
    if args.config_action == "show":
        print(f"# {config_path()}")
        print(json.dumps(asdict(config), indent=2))
        return 0
    if args.config_action == "set":
        for item in args.pairs:
            key, separator, value = item.partition("=")
            if not separator or not hasattr(config, key):
                raise CLIError(f"invalid setting: {item}")
            if key == "telemetry":
                value = value.lower() in {"1", "true", "yes", "on"}
            setattr(config, key, value)
        print(f"Saved {save_config(config)}")
        return 0
    raise CLIError(f"unknown config action: {args.config_action}")


def cmd_ai(args: argparse.Namespace) -> int:
    from kaos.ai.downloader import download_file
    from kaos.ai.models import ModelRecord, ModelRegistry
    from kaos.ai.runtime import LlamaCppRuntime, check_fit
    from kaos.ai.server import run_server

    registry = ModelRegistry()

    if args.ai_action == "list":
        records = registry.list()
        if not records:
            print("No models registered. Install with: kaos ai install --id ... --url ... --sha256 ...")
            return 0
        for record in records:
            state = "installed" if record.installed else "available"
            size = f"{record.size_bytes / 1024**3:.2f} GiB" if record.size_bytes else "unknown size"
            print(f"{record.id}  tier={record.tier}  {state}  {size}  licence={record.licence}")
        return 0

    if args.ai_action == "catalog":
        from kaos.ai.catalog import ModelCatalog

        catalog = ModelCatalog()
        print(f"Manifest: {catalog.signature_detail}")
        for entry in catalog.list(args.tier):
            ready, reason = catalog.installable(entry)
            size = f"{entry.size_bytes / 1e9:.1f} GB" if entry.size_bytes else "unknown"
            state = "ready" if ready else "placeholder"
            print(
                f"{entry.id}  tier={entry.tier}  {entry.quantization}  "
                f"~{size}  {state}  {reason}"
            )
        return 0

    if args.ai_action in ("manifest-sign", "manifest-verify"):
        from kaos.ai.catalog import sign_gpg_manifest, verify_gpg_manifest

        if not args.manifest or not args.signature:
            raise CLIError("--manifest and --signature are required")
        if args.ai_action == "manifest-sign":
            if not args.key:
                raise CLIError("--key is required for manifest-sign")
            ok, detail = sign_gpg_manifest(args.manifest, args.signature, args.key)
        else:
            ok, detail = verify_gpg_manifest(args.manifest, args.signature, args.keyring)
        print(detail)
        return 0 if ok else 1

    if args.ai_action == "install":
        model_dir = Path(load_config().model_dir)
        if args.catalog_id:
            from kaos.ai.catalog import ModelCatalog, verify_gpg_manifest

            catalog = ModelCatalog(args.catalog)
            if args.signature:
                valid, detail = verify_gpg_manifest(
                    catalog.path, args.signature, args.keyring
                )
                if not valid:
                    raise CLIError(f"model manifest signature failed: {detail}")
                print(detail)
            else:
                print(catalog.signature_detail)
            record = catalog.to_record(args.catalog_id)
            destination = model_dir / record.filename
        else:
            required = {
                "id": args.id,
                "url": args.url,
                "sha256": args.sha256,
                "licence": args.licence,
            }
            missing = [key for key, value in required.items() if not value]
            if missing:
                raise CLIError(
                    f"install requires: {', '.join('--' + key for key in missing)}"
                )
            destination = model_dir / (args.filename or f"{args.id}.gguf")
            record = ModelRecord(
                id=args.id,
                tier=args.tier or "A",
                filename=destination.name,
                sha256=args.sha256,
                licence=args.licence,
                source_url=args.url,
                quantization=args.quant,
                context_length=args.context,
                licence_review=os.environ.get("KAOS_LICENCE_REVIEW") == "1",
                size_bytes=None,
                installed=False,
                installed_path="",
                revision=args.revision,
                reviewer=args.reviewer,
                signed_at=args.signed_at,
            )
        path = download_file(record.source_url, destination, record.sha256)
        record.installed = True
        record.installed_path = str(path)
        record.size_bytes = path.stat().st_size
        registry.add(record)
        valid, detail = registry.verify(record.id)
        print(f"Installed {record.id} -> {path}")
        print(detail)
        return 0 if valid else 1

    if args.ai_action in ("verify", "remove"):
        if not args.id:
            raise CLIError("--id is required")
        if args.ai_action == "verify":
            valid, detail = registry.verify(args.id)
            print(detail)
            return 0 if valid else 1
        print(f"Removed {args.id}" if registry.remove(args.id) else f"Unknown model: {args.id}")
        return 0

    if args.ai_action == "serve":
        if not args.id:
            raise CLIError("--id is required")
        record = registry.get(args.id)
        if record is None or not record.installed:
            raise CLIError(f"model is not installed: {args.id}")
        if args.device == "cpu":
            print("WARNING: CPU fallback selected; inference will be slow (ADR-0004).")
        else:
            gpu = {}
            try:
                gpu = api_request(args.api_url, "GET", "/v0/gpu") or {}
            except CLIError:
                pass
            fits, detail = check_fit(gpu, record, args.ctx)
            if not fits:
                raise CLIError(
                    f"VRAM preflight failed: {detail}; use --device cpu for the explicit CPU fallback"
                )
            print(f"VRAM preflight: {detail}")
        runtime = LlamaCppRuntime(port=args.runtime_port)
        runtime.start(record, args.ctx, device=args.device)
        try:
            run_server(port=args.port, registry=registry, runtime=runtime)
        finally:
            runtime.stop()
        return 0

    raise CLIError(f"unknown ai action: {args.ai_action}")


def cmd_update(args: argparse.Namespace) -> int:
    from kaos.core import lifecycle

    action = getattr(args, "update_action", "check") or "check"
    try:
        manifest = lifecycle.load_manifest(getattr(args, "update_manifest", None))
        if action == "check":
            print(json.dumps(lifecycle.check(manifest), indent=2))
            return 0
        if action == "rollback":
            plan = lifecycle.plan_rollback(
                manifest, args.to, image=bool(getattr(args, "image", False))
            )
        elif action == "uninstall":
            plan = lifecycle.plan_uninstall(manifest)
        else:
            raise CLIError(f"unknown update action: {action}")

        if not getattr(args, "apply", False):
            print(json.dumps(plan, indent=2))
            print("Dry run: pass --apply to execute this signed plan.")
            return 0
        if action == "uninstall":
            result = lifecycle.apply_uninstall(plan)
        else:
            result = lifecycle.apply_plan(plan)
        print(json.dumps(result, indent=2))
        return 0 if result.get("ok", True) else 1
    except lifecycle.LifecycleError as error:
        raise CLIError(str(error)) from error


def cmd_agent(args: argparse.Namespace) -> int:
    from kaos.ai.agent import DEFAULT_TOOLS, AgentPolicyStore, AuditLog
    from kaos.ai.mcp import McpError, probe_servers, tool_definitions

    store = AgentPolicyStore()
    policy = store.load()

    if args.agent_action == "mcp-probe":
        try:
            reports = probe_servers()
        except McpError as error:
            raise CLIError(str(error)) from error
        for report in reports:
            if report["status"] == "ok":
                print(
                    f"{report['server']}  ok  discovered={','.join(report['discovered']) or 'none'}  "
                    f"configured={','.join(report['configured']) or 'none'}"
                )
            else:
                print(f"{report['server']}  error  {report['error']}")
        return 1 if any(report["status"] != "ok" for report in reports) else 0

    try:
        mcp_tools = dict(tool_definitions())
    except McpError as error:
        raise CLIError(str(error)) from error

    if args.agent_action == "tools":
        for tool in (*DEFAULT_TOOLS, *mcp_tools.values()):
            approval = "approval-required" if tool.needs_approval else "always-allowed"
            scope = "filesystem" if tool.filesystem else "no-filesystem"
            print(f"{tool.name}  {scope}  {approval}  {tool.description}")
        print(f"Approved: {', '.join(sorted(policy.approved_tools)) or 'none'}")
        print(f"Allowed directories: {', '.join(policy.allowed_directories) or 'none'}")
        return 0

    if args.agent_action in ("approve", "revoke"):
        if not args.tool:
            raise CLIError("--tool is required")
        known = {tool.name for tool in DEFAULT_TOOLS} | set(mcp_tools)
        if args.tool not in known:
            raise CLIError(f"unknown tool: {args.tool}")
        if args.agent_action == "approve":
            policy.approve(args.tool)
        else:
            policy.revoke(args.tool)
        print(f"Saved {store.save(policy)}")
        return 0

    if args.agent_action == "allow-dir":
        if not args.path:
            raise CLIError("--path is required")
        directories = list(policy.allowed_directories)
        resolved = str(Path(args.path).expanduser().resolve())
        if resolved not in directories:
            directories.append(resolved)
        policy = AgentPolicy(
            allowed_directories=tuple(directories),
            approved_tools=tuple(policy.approved_tools),
            allow_untrusted_tools=policy.allow_untrusted_tools,
        )
        print(f"Saved {store.save(policy)}")
        return 0

    if args.agent_action == "audit":
        audit = AuditLog()
        events = audit.read()
        if not events:
            print("No audit events yet.")
            return 0
        for event in events:
            print(
                f"{event.timestamp} [{event.decision}] {event.tool} "
                f"origin={event.origin} reason={event.reason}"
            )
        if args.export:
            print(f"Exported to {audit.export(args.export)}")
        return 0

    raise CLIError(f"unknown agent action: {args.agent_action}")


def cmd_profile(args: argparse.Namespace) -> int:
    from kaos.profiles import get_profile, list_profiles

    if args.profile_action == "list":
        for profile in list_profiles(args.target):
            print(f"{profile.target}/{profile.name}  {profile.summary}")
        return 0

    profile = get_profile(args.target, args.name)
    if profile is None:
        raise CLIError(f"unknown profile: {args.target}/{args.name}")
    print(json.dumps(profile.as_dict(), indent=2))
    return 0


def cmd_desktop(args: argparse.Namespace) -> int:
    from kaos.desktop.licensing import validate
    from kaos.desktop.packaging import validate as validate_packages
    from kaos.desktop.session import AppCatalog, SessionError, launch

    if args.desktop_action == "licenses":
        issues, components = validate()
        for component in components:
            print(f"{component['name']}: {component.get('spdx', '<missing>')}")
        if issues:
            for issue in issues:
                print(f"licence gate failed: {issue}", file=sys.stderr)
            return 1
        print(f"Licence gate passed ({len(components)} components, ADR-0007)")
        return 0

    if args.desktop_action == "packages":
        issues, manifest = validate_packages()
        if manifest is None:
            for issue in issues:
                print(f"package gate failed: {issue}", file=sys.stderr)
            return 1
        for package in manifest.packages:
            adapters = ",".join(package.adapters)
            print(
                f"{package.name}  {package.status}  app={package.app_id}  "
                f"adapters={adapters}  spdx={package.spdx}"
            )
        print(
            f"Release ready: {'yes' if manifest.release_ready else 'no'} "
            f"({len(manifest.packages)} packages)"
        )
        if issues:
            for issue in issues:
                print(f"package gate failed: {issue}", file=sys.stderr)
            return 1
        return 0

    if args.desktop_action == "validate":
        licence_issues, components = validate()
        package_issues, manifest = validate_packages()
        print(f"Components: {len(components)}")
        print(f"Packages: {len(manifest.packages) if manifest else 0}")
        print(f"Release ready: {'yes' if manifest and manifest.release_ready else 'no'}")
        issues = [f"licence: {item}" for item in licence_issues]
        issues.extend(f"package: {item}" for item in package_issues)
        for issue in issues:
            print(f"desktop gate failed: {issue}", file=sys.stderr)
        return 1 if issues else 0

    catalog = AppCatalog()
    if args.desktop_action == "probe":
        from kaos.platform_api.adapters.base import make_adapter

        adapter = make_adapter(getattr(args, "adapter", None))
        info = adapter.system_info()
        print(json.dumps(info, indent=2))
        return 0

    if args.desktop_action == "apps":
        for app in catalog.list():
            support = "wslg" if app.wslg_supported else "native-only"
            print(f"{app.id}  {support}  {app.name}  {app.notes}")
        return 0

    app = catalog.get(args.id)
    if app is None:
        raise CLIError(f"unknown desktop app: {args.id}")
    try:
        command, notes = launch(app, args.adapter, execute=args.execute)
    except SessionError as error:
        raise CLIError(str(error)) from error
    print(f"Command: {' '.join(command)}")
    print(f"Adapter: {args.adapter}")
    print(f"Notes: {notes}")
    if not args.execute:
        print("Dry run; pass --execute to start the application.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="kaos", description="KAOS platform command line")
    parser.add_argument("--api-url", default=load_config().api_url)
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("status", help="show platform status").set_defaults(func=cmd_status)

    doctor_parser = subparsers.add_parser("doctor", help="run platform preflight")
    doctor_parser.add_argument("doctor_args", nargs=argparse.REMAINDER)
    doctor_parser.set_defaults(func=cmd_doctor)

    # A '+' prefix keeps '-report' as a positional token so both
    # `kaos log report` and `kaos log -report` reach the dedicated parser.
    log_parser = subparsers.add_parser(
        "log", help="create and upload diagnostic reports", prefix_chars="+", add_help=False
    )
    log_parser.add_argument("log_args", nargs=argparse.REMAINDER)
    log_parser.set_defaults(func=cmd_log)

    service_parser = subparsers.add_parser("service", help="manage exposed services")
    service_parser.add_argument("action", choices=["list", "expose", "withdraw"])
    service_parser.add_argument("--name")
    service_parser.add_argument("--port", type=int, default=7611)
    service_parser.add_argument("--protocol", choices=["tcp", "udp"], default="tcp")
    service_parser.add_argument("--bind", choices=["loopback", "lan"], default="loopback")
    service_parser.add_argument("--lifetime", choices=["transient", "persistent"], default="transient")
    service_parser.add_argument("--confirm-lan", action="store_true")
    service_parser.add_argument("service_id", nargs="?")
    service_parser.set_defaults(func=cmd_service)

    connect_parser = subparsers.add_parser("connect", help="Windows/Linux interop")
    connect_actions = connect_parser.add_subparsers(dest="connect_action", required=True)

    path_parser = connect_actions.add_parser("path", help="translate a path")
    path_parser.add_argument("path")
    path_parser.add_argument(
        "--direction", choices=["win32->posix", "posix->win32"], default="win32->posix"
    )
    path_parser.set_defaults(func=cmd_connect)

    dirs_parser = connect_actions.add_parser("dirs", help="manage shared directories")
    dirs_actions = dirs_parser.add_subparsers(dest="dirs_action", required=True)
    dirs_actions.add_parser("list", help="list managed directories").set_defaults(func=cmd_connect)
    create_parser = dirs_actions.add_parser("create", help="create a managed directory")
    create_parser.add_argument("path")
    create_parser.add_argument("--owner", choices=["linux", "windows"], default="linux")
    create_parser.add_argument("--case-insensitive", action="store_true")
    create_parser.set_defaults(func=cmd_connect)
    for action in ("check", "release"):
        action_parser = dirs_actions.add_parser(action, help=f"{action} the write lock")
        action_parser.add_argument("path")
        action_parser.add_argument(
            "--actor",
            choices=["linux", "windows"],
            help="side requesting the lock; must match the declared owner",
        )
        action_parser.set_defaults(func=cmd_connect)

    config_parser = subparsers.add_parser("config", help="show or set configuration")
    config_parser.add_argument("config_action", choices=["show", "set"])
    config_parser.add_argument("pairs", nargs="*")
    config_parser.set_defaults(func=cmd_config)

    ai_parser = subparsers.add_parser("ai", help="manage local models and inference")
    ai_parser.add_argument(
        "ai_action",
        nargs="?",
        choices=[
            "list",
            "catalog",
            "install",
            "verify",
            "remove",
            "serve",
            "manifest-sign",
            "manifest-verify",
        ],
        default="list",
    )
    ai_parser.add_argument("--id", help="model identifier")
    ai_parser.add_argument("--url", help="GGUF download URL")
    ai_parser.add_argument("--sha256", help="expected GGUF SHA256")
    ai_parser.add_argument("--licence", help="model licence identifier")
    ai_parser.add_argument("--filename", help="destination filename")
    ai_parser.add_argument("--tier", choices=["A", "B", "C"])
    ai_parser.add_argument("--quant", default="Q4_K_M")
    ai_parser.add_argument("--context", type=int, default=8192)
    ai_parser.add_argument("--port", type=int, default=7612, help="OpenAI-compatible endpoint port")
    ai_parser.add_argument("--runtime-port", type=int, default=7613, help="llama-server port")
    ai_parser.add_argument("--ctx", type=int, default=8192, help="serving context length")
    ai_parser.add_argument("--device", choices=["auto", "cpu"], default="auto")
    ai_parser.add_argument("--manifest", help="path to a model catalogue manifest")
    ai_parser.add_argument("--signature", help="path to a detached GPG signature")
    ai_parser.add_argument("--key", help="GPG key id used to sign a manifest")
    ai_parser.add_argument("--keyring", help="pinned GPG keyring used to verify a manifest")
    ai_parser.add_argument("--catalog", help="signed catalogue used by --catalog-id")
    ai_parser.add_argument("--catalog-id", help="install a reviewed model from the signed catalogue")
    ai_parser.add_argument("--revision", help="exact source revision for a manual install")
    ai_parser.add_argument("--reviewer", help="licence reviewer for a manual install")
    ai_parser.add_argument("--signed-at", help="manifest signing date for a manual install")
    ai_parser.set_defaults(func=cmd_ai)

    agent_parser = subparsers.add_parser("agent", help="manage agent tool permissions and audit log")
    agent_actions = agent_parser.add_subparsers(dest="agent_action", required=True)

    agent_actions.add_parser("tools", help="list tools and current approvals").set_defaults(
        func=cmd_agent
    )
    for action in ("approve", "revoke"):
        action_parser = agent_actions.add_parser(action, help=f"{action} a tool")
        action_parser.add_argument("--tool", required=True)
        action_parser.set_defaults(func=cmd_agent)
    allow_dir_parser = agent_actions.add_parser(
        "allow-dir", help="declare a directory agents may access"
    )
    allow_dir_parser.add_argument("--path", required=True)
    allow_dir_parser.set_defaults(func=cmd_agent)
    audit_parser = agent_actions.add_parser("audit", help="show the local tool-call audit log")
    audit_parser.add_argument("--export", help="explicitly export the log to a file")
    audit_parser.set_defaults(func=cmd_agent)
    agent_actions.add_parser("mcp-probe", help="probe configured MCP servers").set_defaults(
        func=cmd_agent
    )

    profile_parser = subparsers.add_parser("profile", help="list deployment profiles")
    profile_actions = profile_parser.add_subparsers(dest="profile_action", required=True)
    list_profile_parser = profile_actions.add_parser("list", help="list profiles")
    list_profile_parser.add_argument(
        "--target", choices=["wsl", "native"], help="filter by target"
    )
    list_profile_parser.set_defaults(func=cmd_profile)
    show_profile_parser = profile_actions.add_parser("show", help="show one profile")
    show_profile_parser.add_argument("target", choices=["wsl", "native"])
    show_profile_parser.add_argument("name", choices=["desktop", "server", "developer"])
    show_profile_parser.set_defaults(func=cmd_profile)

    desktop_parser = subparsers.add_parser("desktop", help="desktop apps and licence gate")
    desktop_actions = desktop_parser.add_subparsers(dest="desktop_action", required=True)
    desktop_actions.add_parser("apps", help="list desktop applications").set_defaults(
        func=cmd_desktop
    )
    desktop_actions.add_parser("licenses", help="validate ADR-0007 SPDX gate").set_defaults(
        func=cmd_desktop
    )
    desktop_actions.add_parser("packages", help="list and validate desktop packages").set_defaults(
        func=cmd_desktop
    )
    desktop_actions.add_parser("validate", help="run the full desktop release gate").set_defaults(
        func=cmd_desktop
    )
    probe_parser = desktop_actions.add_parser("probe", help="probe desktop session support")
    probe_parser.add_argument("--adapter", choices=["wsl", "native"], default=None)
    probe_parser.set_defaults(func=cmd_desktop)
    launch_parser = desktop_actions.add_parser("launch", help="build an app launch plan")
    launch_parser.add_argument("--id", required=True)
    launch_parser.add_argument("--adapter", choices=["wsl", "native"], default="native")
    launch_parser.add_argument("--execute", action="store_true")
    launch_parser.set_defaults(func=cmd_desktop)

    update_parser = subparsers.add_parser(
        "update", help="inspect and roll back signed userspace artifacts"
    )
    update_parser.set_defaults(func=cmd_update, update_action="check")
    update_actions = update_parser.add_subparsers(dest="update_action")

    check_update = update_actions.add_parser("check", help="show signed and installed versions")
    check_update.add_argument("--manifest", dest="update_manifest", default=None)
    check_update.set_defaults(func=cmd_update)

    rollback_update = update_actions.add_parser("rollback", help="restore an exact signed version")
    rollback_update.add_argument("--to", required=True)
    rollback_update.add_argument("--image", action="store_true", help="also restore the signed WSL image")
    rollback_update.add_argument("--apply", action="store_true", help="execute the verified plan")
    rollback_update.add_argument("--manifest", dest="update_manifest", default=None)
    rollback_update.set_defaults(func=cmd_update)

    uninstall_update = update_actions.add_parser("uninstall", help="remove KAOS userspace")
    uninstall_update.add_argument("--apply", action="store_true", help="execute the verified plan")
    uninstall_update.add_argument("--manifest", dest="update_manifest", default=None)
    uninstall_update.set_defaults(func=cmd_update)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args) or 0)
    except CLIError as error:
        print(f"kaos: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
