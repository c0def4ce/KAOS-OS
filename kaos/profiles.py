"""Deployment profiles shared by KAOS Core and the CLI.

KAOS.txt section 3.1 separates targets (WSL 2, native Linux) from profiles
(Desktop, Server, Developer). This module is the declarative source of truth
for what each profile installs and which Platform API domains it needs.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Profile:
    name: str
    target: str
    summary: str
    package_groups: tuple[str, ...]
    api_domains: tuple[str, ...]
    desktop_session: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "target": self.target,
            "summary": self.summary,
            "package_groups": list(self.package_groups),
            "api_domains": list(self.api_domains),
            "desktop_session": self.desktop_session,
        }


PROFILES: tuple[Profile, ...] = (
    Profile(
        name="desktop",
        target="wsl",
        summary="Individual KAOS apps integrated into the Windows desktop via WSLg",
        package_groups=("core", "connect", "ai-tier-a", "desktop-apps"),
        api_domains=("system", "services", "paths", "gpu", "secrets"),
        desktop_session="wslg-app",
    ),
    Profile(
        name="server",
        target="wsl",
        summary="Headless KAOS services under WSL with explicit lifecycle caveats",
        package_groups=("core", "connect", "server"),
        api_domains=("system", "services", "paths", "gpu", "secrets"),
        desktop_session="none",
    ),
    Profile(
        name="developer",
        target="wsl",
        summary="Developer toolchain with WSL-aware storage and GPU development tools",
        package_groups=("core", "connect", "developer", "gpu-dev", "containers"),
        api_domains=("system", "services", "paths", "gpu", "secrets"),
        desktop_session="wslg-app",
    ),
    Profile(
        name="desktop",
        target="native",
        summary="Full KAOS Qt shell session on native Ubuntu",
        package_groups=("core", "kaos-shell", "ai-tier-a", "desktop-apps"),
        api_domains=("system", "services", "paths", "gpu", "secrets", "telemetry"),
        desktop_session="kaos-shell",
    ),
    Profile(
        name="server",
        target="native",
        summary="Headless KAOS server with systemd and firewall integration",
        package_groups=("core", "server"),
        api_domains=("system", "services", "paths", "gpu", "secrets", "telemetry"),
        desktop_session="none",
    ),
    Profile(
        name="developer",
        target="native",
        summary="Developer toolchain with native GPU development and containers",
        package_groups=("core", "developer", "gpu-dev", "containers"),
        api_domains=("system", "services", "paths", "gpu", "secrets", "telemetry"),
        desktop_session="none",
    ),
)


def list_profiles(target: str | None = None) -> list[Profile]:
    if target is None:
        return list(PROFILES)
    return [profile for profile in PROFILES if profile.target == target]


def get_profile(target: str, name: str) -> Profile | None:
    for profile in PROFILES:
        if profile.target == target and profile.name == name:
            return profile
    return None
