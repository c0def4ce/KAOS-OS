// KAOS-OS project website interactions.
// Keep status descriptions aligned with docs/release and docs/validation in the repository.

function showToast(message) {
  const container = document.getElementById('toast-container');
  if (!container) return;
  const toast = document.createElement('div');
  toast.className = 'px-4 py-2.5 rounded-xl bg-kaos-elevated border border-kaos-cyan text-xs font-mono text-white shadow-xl';
  toast.textContent = message;
  container.appendChild(toast);
  window.setTimeout(() => {
    toast.style.opacity = '0';
    window.setTimeout(() => toast.remove(), 250);
  }, 2400);
}

async function copyTextToClipboard(value, label) {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(value);
    } else {
      const field = document.createElement('textarea');
      field.value = value;
      field.setAttribute('readonly', '');
      field.style.position = 'fixed';
      field.style.opacity = '0';
      document.body.appendChild(field);
      field.select();
      const copied = document.execCommand('copy');
      field.remove();
      if (!copied) throw new Error('Clipboard unavailable');
    }
    showToast(`Copied ${label}`);
  } catch (error) {
    showToast('Copy failed — select the text manually');
  }
}

const archLayers = {
  core: {
    number:'LAYER 01', title:'KAOS Core', subtitle:'Ubuntu 26.04.1 LTS foundation, packages and services',
    description:'The Ubuntu-based foundation for the WSL-first platform. The tracked implementation includes signed package workflows, WSL provisioning and diagnostics through the kaos CLI; native system integration continues separately.',
    status:'WSL foundation validated · native integration in progress',
    capabilities:[
      'Ubuntu 26.04.1 LTS base and shared package foundation',
      'GPG-signed package workflows and tamper verification',
      'WSL provisioning, OOBE and preflight diagnostics through kaos doctor',
      'Native installer and full system integration remain part of the stable-v1 work'
    ],
    snippet:'$ python3 -m kaos doctor\\n[OK] Base OS      : Ubuntu 26.04.1 LTS\\n[OK] Package Repo : GPG signature verified\\n[OK] Adapter      : wsl2\\n[INFO] Native     : development target'
  },
  ai: {
    number:'LAYER 02', title:'KAOS AI', subtitle:'Local inference, signed models and hardware-aware serving',
    description:'Local intelligence built around model verification and hardware-aware serving. The repository includes CPU and AMD ROCm/HIP inference paths, with VRAM preflight through the Platform API.',
    status:'CPU and AMD ROCm/HIP inference validated',
    capabilities:[
      'GPG manifest and signature verification before model installation',
      'Pinned llama.cpp server for CPU or AMD RDNA 4 (gfx1200) ROCm/HIP',
      'Live VRAM preflight checks through Platform API /v0/gpu',
      'Model selection depends on available system memory and GPU resources'
    ],
    snippet:'$ python3 -m kaos ai manifest-verify --help\\n[VERIFIED] Model manifest and signature\\n[GPU] /v0/gpu -> device preflight\\n[INFO] Runtime  : CPU or ROCm/HIP'
  },
  connect: {
    number:'LAYER 03', title:'KAOS Connect', subtitle:'Windows/Linux interoperability and shared storage',
    description:'The WSL interoperability boundary. Connect provides managed shared-directory ownership, path translation and service integration; it should not be described as unrestricted automatic bidirectional filesystem synchronisation.',
    status:'WSL integration and shared-directory controls have evidence',
    capabilities:[
      'Managed shared directories with explicit ownership and locking',
      'Windows (Win32) and Linux (POSIX) path translation',
      'Windows Credential Manager integration on WSL 2',
      'Loopback-bound service exposure and network metadata'
    ],
    snippet:'{\\n  "adapterId": "wsl2",\\n  "sharedDir": "/home/kaos/Shared",\\n  "ownerPolicy": "linux-authoritative",\\n  "apiBind": "127.0.0.1"\\n}'
  },
  desktop: {
    number:'LAYER 04', title:'KAOS Desktop', subtitle:'Qt/KF6 shell development and WSLg applications',
    description:'The graphical experience adapts to the host. WSL supports individual Linux GUI applications through WSLg. The custom Qt/KF6 shell is a native Linux development target; its stable shipped session is not yet complete.',
    status:'WSLg app integration validated · native session partial',
    capabilities:[
      'Individual X11/Wayland GUI applications through WSLg',
      'Qt6 and KDE Frameworks 6 shell packages built and signed',
      'Native shell and virtual-machine pilot evidence exists',
      'A stable shipped Wayland desktop session remains planned'
    ],
    snippet:'$ python3 -m kaos desktop probe\\n[OK] Toolkit      : Qt6 + KF6 packages\\n[OK] WSL Mode     : WSLg app integration\\n[INFO] Native     : session release_ready=false'
  },
  developer: {
    number:'LAYER 05', title:'KAOS Developer', subtitle:'Toolchains, coding agents and reproducible validation',
    description:'A developer-oriented environment with guardrailed agent tooling and reproducible validation. The WSL Developer profile and rootless Podman have evidence; the expanded cross-adapter toolchain matrix remains planned.',
    status:'Core developer profile evidence · expanded matrix planned',
    capabilities:[
      'Agent tool execution defaults to deny and requires explicit approval',
      'Scoped filesystem access governed by local configuration',
      'WSL Developer profile and rootless Podman validation',
      'Expanded C/C++ toolchain acceptance across WSL and native adapters remains planned'
    ],
    snippet:'# KAOS agent policy\\nmcp_tools_default = "deny"\\nfilesystem_scope  = "/home/kaos/workspace"\\ngit_auto_push     = false'
  }
};

function selectArchLayer(key) {
  const layer = archLayers[key];
  if (!layer) return;
  Object.keys(archLayers).forEach((name) => {
    const button = document.getElementById(`layer-btn-${name}`);
    if (!button) return;
    const active = name === key;
    button.classList.toggle('is-active', active);
    button.setAttribute('aria-selected', String(active));
    if (active) button.setAttribute('tabindex', '0');
    else button.setAttribute('tabindex', '-1');
  });
  const panel = document.getElementById('arch-detail-panel');
  if (!panel) return;
  panel.replaceChildren();
  const kicker = document.createElement('div');
  kicker.className = 'detail-kicker';
  const number = document.createElement('span');
  number.textContent = layer.number;
  const status = document.createElement('span');
  status.textContent = layer.status;
  kicker.append(number, status);
  const heading = document.createElement('h3');
  heading.textContent = layer.title;
  const subtitle = document.createElement('p');
  subtitle.className = 'detail-subtitle';
  subtitle.textContent = layer.subtitle;
  const description = document.createElement('p');
  description.className = 'detail-description';
  description.textContent = layer.description;
  const list = document.createElement('ul');
  layer.capabilities.forEach((item) => {
    const li = document.createElement('li');
    li.textContent = item;
    list.appendChild(li);
  });
  const code = document.createElement('pre');
  code.textContent = layer.snippet;
  panel.append(kicker, heading, subtitle, description, list, code);
}

const terminalSnippets = {
  install: `# Import a built KAOS WSL package (PowerShell)\\nwsl --install --from-file .\\\\kaos.wsl\\n\\n# Run the preflight diagnostic inside the distribution\\nwsl -d kaos --exec kaos doctor`,
  ai: `# Inspect the AI commands available in this checkout\\npython3 -m kaos ai --help\\n\\n# Verify a model manifest using the repository's documented inputs\\npython3 -m kaos ai manifest-verify --help\\n\\n# Check the GPU preflight endpoint after starting the platform API\\ncurl http://127.0.0.1:7612/v0/gpu`,
  test: `# Run the repository validation entry points\\npy tools/ci/validate.py\\npy tools/ci/release_gate.py --json\\npy -m unittest discover -s tests -q\\npy tools/test/run.py --local-only`
};
let activeTerminal = 'install';

function switchTerminalTab(key) {
  if (!Object.prototype.hasOwnProperty.call(terminalSnippets, key)) return;
  activeTerminal = key;
  Object.keys(terminalSnippets).forEach((name) => {
    const button = document.getElementById(`term-tab-${name}`);
    if (!button) return;
    const active = name === key;
    button.classList.toggle('tab-active', active);
    button.setAttribute('aria-selected', String(active));
    button.setAttribute('tabindex', active ? '0' : '-1');
  });
  const output = document.getElementById('terminal-output');
  if (output) output.textContent = terminalSnippets[key];
}

function copyCurrentTerminal() {
  copyTextToClipboard(terminalSnippets[activeTerminal], 'commands');
}

document.addEventListener('DOMContentLoaded', () => {
  const menuButton = document.getElementById('mobile-menu-btn');
  const menu = document.getElementById('mobile-menu');
  if (menuButton && menu) {
    menuButton.addEventListener('click', () => {
      const open = menu.classList.toggle('hidden') === false;
      menuButton.setAttribute('aria-expanded', String(open));
    });
    menu.querySelectorAll('a').forEach((link) => link.addEventListener('click', () => {
      menu.classList.add('hidden');
      menuButton.setAttribute('aria-expanded', 'false');
    }));
  }
  selectArchLayer('ai');
  switchTerminalTab('install');

  // Keyboard support for the architecture tabs.
  document.querySelectorAll('[role="tab"][id^="layer-btn-"]').forEach((tab) => {
    tab.addEventListener('keydown', (event) => {
      if (!['ArrowUp','ArrowDown','Home','End'].includes(event.key)) return;
      event.preventDefault();
      const tabs = [...document.querySelectorAll('[role="tab"][id^="layer-btn-"]')];
      const index = tabs.indexOf(tab);
      const next = event.key === 'Home' ? 0 : event.key === 'End' ? tabs.length - 1 :
        (index + (event.key === 'ArrowDown' ? 1 : -1) + tabs.length) % tabs.length;
      tabs[next].focus();
      const key = tabs[next].id.replace('layer-btn-', '');
      selectArchLayer(key);
    });
  });
});
