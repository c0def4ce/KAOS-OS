// --- Toast Helper ---
function showToast(message) {
  const container = document.getElementById('toast-container');
  if (!container) return;
  const toast = document.createElement('div');
  toast.className = 'px-4 py-2.5 rounded-xl bg-kaos-elevated border border-kaos-cyan text-xs font-mono text-white shadow-xl transition-opacity duration-300';
  toast.textContent = message;
  container.appendChild(toast);
  setTimeout(() => {
    toast.style.opacity = '0';
    setTimeout(() => toast.remove(), 300);
  }, 2800);
}

function copyTextToClipboard(text, label) {
  const textarea = document.createElement('textarea');
  textarea.value = text;
  textarea.style.position = 'fixed';
  textarea.style.opacity = '0';
  document.body.appendChild(textarea);
  textarea.select();
  try {
    document.execCommand('copy');
    showToast(`Copied ${label}`);
  } catch (err) {
    showToast('Copy failed');
  }
  document.body.removeChild(textarea);
}

// --- Mobile Menu ---
const mobileMenuBtn = document.getElementById('mobile-menu-btn');
if (mobileMenuBtn) {
  mobileMenuBtn.addEventListener('click', () => {
    const menu = document.getElementById('mobile-menu');
    if (menu) menu.classList.toggle('hidden');
  });
}

// --- Interactive 5-Layer Architecture Explorer ---
const archLayers = {
  core: {
    number: 'LAYER 01',
    accent: 'cyan',
    title: 'KAOS Core',
    subtitle: 'Ubuntu 26.04.1 LTS Foundation, Services & Security',
    description: 'The bedrock of the operating system. KAOS Core manages declarative system state, GPG-signed .deb repositories, interactive OOBE provisioning, and environment diagnostics via the kaos CLI.',
    capabilities: [
      'Built on Ubuntu 26.04.1 LTS ("Resolute Raccoon") with 10-year security support window',
      'GPG-signed apt repositories with tamper rejection and package rollback',
      'Preflight diagnostics via kaos doctor checking WSL build, drivers, and mounts',
      'Zero-telemetry default policy with explicit operator control'
    ],
    snippetTitle: 'kaos/ & tools/doctor/',
    snippet: `$ python3 -m kaos doctor
[OK] Base OS      : Ubuntu 26.04.1 LTS (Resolute Raccoon)
[OK] Package Repo : GPG signature verified (tamper-check passed)
[OK] Adapter      : wsl2 (Store build 2.4.4+)
[OK] Telemetry    : disabled (0 events emitted)`
  },
  ai: {
    number: 'LAYER 02',
    accent: 'magenta',
    title: 'KAOS AI',
    subtitle: 'Local Inference, Model Management & GPU Acceleration',
    description: 'First-class local intelligence built around cryptographic model verification and hardware-aware serving. Models stay decoupled from the lean 396 MB base rootfs and run on CPU or AMD ROCm/HIP.',
    capabilities: [
      'GPG manifest and signature verification before installing any GGUF model',
      'Pinned llama.cpp server compiled for CPU or AMD RDNA 4 (gfx1200) ROCm/HIP',
      'Live VRAM preflight checks via Platform API /v0/gpu before loading weights',
      'Modular model tiers from compact 0.5B/4B assistants to multi-agent runtimes'
    ],
    snippetTitle: 'kaos ai serve --id qwen2.5-0.5b-instruct-q4-k-m',
    snippet: `$ python3 -m kaos ai manifest-verify \\
    --manifest docs/ai/qwen2.5-0.5b-instruct-q4-k-m.json \\
    --signature docs/ai/qwen2.5-0.5b-instruct-q4-k-m.sig \\
    --keyring docs/ai/kaos-model-keyring.gpg
[VERIFIED] SHA256 & GPG signature valid (Apache-2.0)
[GPU] /v0/gpu -> gfx1200 detected (14.9 GB VRAM free) • API on :7612`
  },
  connect: {
    number: 'LAYER 03',
    accent: 'cyan',
    title: 'KAOS Connect',
    subtitle: 'Windows/Linux Interoperability, Shared Storage & Networking',
    description: 'Bridges Windows 11 and Linux cleanly through the frozen Platform API v0 boundary—eliminating fragile path hacks, filesystem lock corruption, and ad-hoc port scripts.',
    capabilities: [
      'Managed bidirectional /home/<user>/Shared directories with explicit ownership & locking',
      'Bidirectional win32 <-> posix path translation (/v0/paths/translate)',
      'Windows Credential Manager secret vault integration on WSL 2',
      'Loopback-bound service exposure with clear port forwarding metadata'
    ],
    snippetTitle: 'Platform API v0 (/v0/paths/translate & /v0/services/expose)',
    snippet: `{
  "adapterId": "wsl2",
  "sharedDir": "/home/kaos/Shared",
  "ownerPolicy": "linux-authoritative (lockd active)",
  "secretsBackend": "windows-credential-manager",
  "apiBind": "127.0.0.1 (loopback-only)"
}`
  },
  desktop: {
    number: 'LAYER 04',
    accent: 'magenta',
    title: 'KAOS Desktop',
    subtitle: 'Custom Qt/KF6 Desktop Shell & WSLg App Integration',
    description: 'Adapts the graphical experience to the host environment: a full custom Qt/KF6 shell (kaos-session) on native hardware, or seamless individual Linux GUI windows on Windows 11 via WSLg.',
    capabilities: [
      'Custom Qt6 + KDE Frameworks (KF6) desktop session for bare-metal Linux',
      'Individual X11/Wayland GUI app windows on Windows 11 via WSLg',
      'Start-menu shortcuts, taskbar pinning, and Windows Terminal profile templates',
      'WSL Desktop validated for individual apps; full shell is native-only per ADR-0001',
      'Validated via python3 -m kaos desktop validate, probe & tools/desktop/validate-wsl-profile.sh'
    ],
    snippetTitle: 'python3 -m kaos desktop probe',
    snippet: `$ python3 -m kaos desktop probe
[OK] Toolkit      : Qt6 + KDE Frameworks 6 (KF6)
[OK] WSL Mode     : WSLg individual app integration active
[OK] Native Target: signed Qt/KF6 deps; package manifest release_ready=false`
  },
  developer: {
    number: 'LAYER 05',
    accent: 'cyan',
    title: 'KAOS Developer',
    subtitle: 'Coding Agents, Terminals, Git & Guardrailed Automation',
    description: 'A high-velocity workspace combining native Linux ext4 filesystem throughput with guardrailed AI coding agents, pre-wired toolchains, and deterministic CI validation.',
    capabilities: [
      'Native Linux ext4 I/O speed for Git repositories, builds, and containers',
      'MCP agent tool execution is deny-by-default and requires explicit operator approval',
      'Scoped filesystem access governed strictly by local configuration',
      'Full Python, C/C++, ROCm/HIP SDKs, and offline CI validation suites'
    ],
    snippetTitle: 'Guardrailed Agent & Workspace Policy',
    snippet: `# KAOS Agent & MCP Execution Policy
mcp_tools_default   = "deny"          # Explicit user approval required
filesystem_scope    = "/home/kaos/workspace"
git_auto_push       = false           # Never pushes without consent
workspace_fs        = "ext4 (native Linux throughput)"`
  }
};

function selectArchLayer(key) {
  const layer = archLayers[key];
  if (!layer) return;

  const isMagenta = layer.accent === 'magenta';
  const badgeColor = isMagenta ? 'text-kaos-magenta bg-kaos-magenta/15 border-kaos-magenta/30' : 'text-kaos-cyan bg-kaos-cyan/15 border-kaos-cyan/30';
  const dotColor = isMagenta ? 'text-kaos-magenta' : 'text-kaos-cyan';

  // Update left stack card styles
  ['developer', 'desktop', 'connect', 'ai', 'core'].forEach((k, idx) => {
    const btn = document.getElementById(`layer-btn-${k}`);
    if (!btn) return;
    const item = archLayers[k];
    const numStr = String(5 - idx).padStart(2, '0');
    const itemMagenta = item.accent === 'magenta';

    if (k === key) {
      btn.className = itemMagenta
        ? 'arch-layer-card w-full text-left p-4 rounded-2xl bg-kaos-surface border-2 border-kaos-magenta bg-kaos-magenta/5 transition flex items-center justify-between group shadow-lg'
        : 'arch-layer-card w-full text-left p-4 rounded-2xl bg-kaos-surface border-2 border-kaos-cyan bg-kaos-cyan/5 transition flex items-center justify-between group shadow-lg';
      btn.innerHTML = `
        <div class="flex items-center gap-4">
          <span class="w-9 h-9 rounded-xl ${itemMagenta ? 'bg-kaos-magenta text-white' : 'bg-kaos-cyan text-kaos-bg'} flex items-center justify-center font-mono text-xs font-bold">${numStr}</span>
          <div>
            <div class="font-bold text-white text-base">${item.title}</div>
            <div class="text-xs text-slate-300">${item.subtitle.split(',')[0]}</div>
          </div>
        </div>
        <span class="font-mono text-xs font-bold ${itemMagenta ? 'text-kaos-magenta' : 'text-kaos-cyan'}">ACTIVE</span>
      `;
    } else {
      btn.className = 'arch-layer-card w-full text-left p-4 rounded-2xl bg-kaos-surface border border-kaos-border hover:border-slate-600 transition flex items-center justify-between group';
      btn.innerHTML = `
        <div class="flex items-center gap-4">
          <span class="w-9 h-9 rounded-xl bg-kaos-elevated border border-kaos-border flex items-center justify-center font-mono text-xs font-bold ${itemMagenta ? 'text-kaos-magenta' : 'text-kaos-cyan'}">${numStr}</span>
          <div>
            <div class="font-bold text-white text-base">${item.title}</div>
            <div class="text-xs text-slate-400">${item.subtitle.split(',')[0]}</div>
          </div>
        </div>
        <span class="font-mono text-xs text-slate-500">→</span>
      `;
    }
  });

  // Render right detail panel
  const panel = document.getElementById('arch-detail-panel');
  if (panel) {
    panel.innerHTML = `
      <div class="space-y-5">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <span class="px-3 py-1 rounded-full border font-mono text-xs font-bold ${badgeColor}">${layer.number}</span>
          <span class="font-mono text-xs text-slate-400">${layer.snippetTitle}</span>
        </div>

        <div>
          <h3 class="text-2xl sm:text-3xl font-extrabold text-white">${layer.title}</h3>
          <p class="font-mono text-xs sm:text-sm ${dotColor} mt-1">${layer.subtitle}</p>
        </div>

        <p class="text-sm sm:text-base text-slate-300 leading-relaxed">
          ${layer.description}
        </p>

        <ul class="space-y-2.5 pt-1 text-xs sm:text-sm text-slate-300">
          ${layer.capabilities.map(cap => `
            <li class="flex items-start gap-2.5">
              <span class="${dotColor} font-mono font-bold mt-0.5">▸</span>
              <span>${cap}</span>
            </li>
          `).join('')}
        </ul>
      </div>

      <div class="mt-6 pt-5 border-t border-kaos-border">
        <div class="font-mono text-[11px] uppercase tracking-wider text-slate-500 mb-2">Live Layer Interface</div>
        <pre class="p-4 rounded-2xl bg-[#05060a] border border-kaos-border font-mono text-xs text-slate-200 overflow-x-auto leading-relaxed">${layer.snippet}</pre>
      </div>
    `;
  }
}

// --- Hero / Quickstart Terminal Tabs ---
const terminalSnippets = {
  install: `# 1. Import KAOS into WSL 2 (Windows PowerShell)
PS> wsl --install --from-file .\\kaos.wsl
PS> wsl -d kaos --exec kaos doctor

# 2. Or run directly from the repo inside WSL
$ export PYTHONPATH="$PWD"
$ python3 -m kaos status
$ python3 -m kaos profile list`,
  ai: `# Verify GPG signature & install a local GGUF model
$ python3 -m kaos ai manifest-verify \\
    --manifest docs/ai/qwen2.5-0.5b-instruct-q4-k-m.json \\
    --signature docs/ai/qwen2.5-0.5b-instruct-q4-k-m.sig \\
    --keyring docs/ai/kaos-model-keyring.gpg

$ python3 -m kaos ai install --catalog-id qwen2.5-0.5b-instruct-q4-k-m

# Serve on CPU or AMD ROCm/HIP (with /v0/gpu VRAM preflight)
$ python3 -m kaos.platform_api.server &
$ python3 -m kaos ai serve --id qwen2.5-0.5b-instruct-q4-k-m`,
  desktop: `# Validate Qt/KF6 desktop components in WSLg
$ python3 -m kaos desktop validate
$ python3 -m kaos desktop probe

# Build signed desktop .deb packages & local apt repo
$ ./tools/desktop/build-desktop.sh /tmp/kaos-desktop-artifacts \\
    'KAOS Desktop <desktop@kaos.invalid>'`
};

let activeTerminal = 'install';

function switchTerminalTab(key) {
  activeTerminal = key;
  ['install', 'ai', 'desktop'].forEach(k => {
    const btn = document.getElementById(`term-tab-${k}`);
    if (!btn) return;
    if (k === key) {
      btn.classList.add('tab-active');
      btn.classList.remove('border-transparent', 'text-slate-400');
    } else {
      btn.classList.remove('tab-active');
      btn.classList.add('border-transparent', 'text-slate-400');
    }
  });
  const out = document.getElementById('terminal-output');
  if (out) out.textContent = terminalSnippets[key];
}

function copyCurrentTerminal() {
  copyTextToClipboard(terminalSnippets[activeTerminal], 'commands');
}

window.addEventListener('DOMContentLoaded', () => {
  selectArchLayer('ai');
  switchTerminalTab('install');
});