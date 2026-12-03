# KAOS-OS Network Configuration

## Overview

KAOS-OS uses **NetworkManager** as its network backend on native installs, with
**netplan** as the configuration frontend. DHCP is used for IPv4 and IPv6 on all
Ethernet interfaces (`en*`, `enp*`). WiFi is managed by NetworkManager and the
Plasma NM applet.

## Files

| File | Purpose |
|------|---------|
| `tools/build/config/netplan/01-kaos-network.yaml` | Netplan config: DHCP on all Ethernet interfaces, rendered via NetworkManager |
| `/etc/resolv.conf` | Symlink to `/run/systemd/resolve/stub-resolv.conf` (managed by systemd-resolved) |
| `/etc/NetworkManager/NetworkManager.conf` | NM configuration: `ifupdown` unmanaged, WiFi MAC randomization disabled |
| `/etc/ufw/ufw.conf` | UFW enabled: `DEFAULT_INPUT_POLICY="DROP"`, `DEFAULT_OUTPUT_POLICY="ACCEPT"` |

## resolv.conf fix (WSL build artifact)

Images built inside WSL capture `/etc/resolv.conf` as a static file containing
the WSL-internal nameserver `10.255.255.254`, which is unreachable on native
hardware. On first boot of a native install, `kaos-firstboot` ensures
`/etc/resolv.conf` is a symlink to `/run/systemd/resolve/stub-resolv.conf` so
that systemd-resolved manages DNS resolution.

Do not hardcode nameservers in `/etc/resolv.conf` — systemd-resolved is the
authoritative DNS resolver on KAOS-OS native installs.

## UFW firewall

Target policy (verified on the Toshiba master build):

- **Incoming:** DENY (default)
- **Outgoing:** ACCEPT (default)
- **Forward:** DENY (default)
- **Loopback:** ALLOW

This matches the required UFW target: deny incoming, allow outgoing, allow only
loopback.

## Validation

- `NetworkManager.service` — enabled
- `systemd-resolved.service` — enabled
- `netplan-configure.service` — enabled (generates config from netplan YAML)
- `ufw.service` — enabled

No interface will receive an IP address on first boot without the netplan
configuration file present at `/etc/netplan/01-kaos-network.yaml`.
