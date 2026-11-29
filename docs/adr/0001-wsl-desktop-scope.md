# ADR-0001: WSL desktop scope

- Status: Accepted
- Date: 2026-11-29
- Supersedes: nothing
- Related: `KAOS.txt` v0.2 sections 3.3, 6, 7

## Context

The original brief promised "optional KAOS Desktop" in the WSL release while
also describing a custom Qt/KDE shell with Plasma functionality. Microsoft
documents WSLg as an app-integration layer: Linux X11 and Wayland applications
appear in Start, the taskbar, alt-tab and the shared clipboard, but WSLg
explicitly does **not** provide a full desktop experience.

A full KAOS Plasma-style session inside WSL would require a separate display
path (RDP, VNC or a third-party X server), a compositor, input capture and
its own lifecycle management. That is a separate product, with performance
and support costs, and it conflicts with the WSL-first priority of shipping
a usable platform quickly.

## Decision

For v1:

1. The WSL profile ships **individual KAOS applications** launched through
   WSLg. The Start-menu shortcut and Windows Terminal profile are generated
   by the distribution's `wsl-distribution.conf`.
2. The **full custom Qt/KAOS shell is native-only**. It is not attempted as
   a WSL session in v1.
3. KDE integration on WSL means KDE *applications* and Frameworks-based
   components that run as ordinary WSLg clients.
4. A full-session-on-WSL feature requires a new ADR and an explicit external
   display path; it is out of scope for v1.

## Consequences

### Positive

- Uses a documented, supported Microsoft integration surface.
- Avoids building and supporting a compositor and remote-display stack.
- Keeps the WSL-first milestone focused on Core, Connect and AI.
- Windows and Linux applications share one desktop, which matches the
  "hybrid" intent better than a nested desktop.

### Negative

- Users who expected a full KAOS desktop under Windows will not get one in
  v1; this must be stated plainly in installation and documentation.
- The KAOS shell cannot be dogfooded on the primary target until the native
  profile exists.

### Neutral

- KAOS Desktop's MVP still reuses KDE Frameworks and selected Plasma
  components on the native target, subject to the licensing review recorded
  in `KAOS.txt` v0.2 section 6.1.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| Full Plasma session in WSLg | Unsupported by WSLg; desktop-focused tools may not work; no compositor lifecycle. |
| RDP/VNC/external X server | Viable later, but adds a remote display dependency and a second input model. |
| Native-only KAOS, drop WSL desktop | Rejected: contradicts the WSL-first priority and loses Windows app integration. |

## Validation

- A clean WSL install produces a Start-menu entry and Windows Terminal
  profile for KAOS.
- PoC record (2026-11-29): the installed KAOS distro exposed `DISPLAY=:0`,
  `WAYLAND_DISPLAY=wayland-0` and X11/Wayland sockets, and `xdpyinfo`
  connected to the WSLg display. Clipboard and alt-tab with a real KDE app
  remain to be validated.
- A representative KDE application starts via WSLg with clipboard and
  alt-tab working.
- No KAOS component attempts to start a desktop session inside WSL.
- Documentation states the app-level scope before download.
