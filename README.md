# KubeDeck

A modern **PySide6** desktop Kubernetes client with built-in **SSH bastion (jump host) support**, designed for organizations that restrict Kubernetes access behind an SSH host where the `kubeconfig` lives remotely.

## Features

- **Flexible Connections** (`Connections` dialog):
  - **Local Kubeconfig** — connect directly (VPN or local cluster).
  - **SSH Remote `kubectl`** *(recommended for bastions)* — runs `kubectl --kubeconfig <remote_path>` over SSH. Works without local `kubectl` and supports internal DNS, private CAs, and exec credential plugins on the remote host.
  - **SSH Tunnel + Local `kubectl`** — fetches remote `kubeconfig`, opens a local TCP tunnel (`127.0.0.1:<free_port> → <k8s-api>:<port>`), rewrites the server URL in a restricted `0600` temp kubeconfig while preserving TLS verification (`tls-server-name`), and runs your local `kubectl`.
  - **Auto-Detect** remote kubeconfig paths (`~/.kube/config`, `~/.kube/*.yaml`, `/etc/kubernetes/admin.conf`, `/etc/rancher/k3s/k3s.yaml`).
  - Passwords and key passphrases are **never saved to disk**.
  - Supports **Paramiko** (built-in password/key auth & port forwarding) and falls back to system **OpenSSH** (`ssh`, `~/.ssh/config`, `ProxyJump` / `-J`).
- **Restricted Dev RBAC Friendly**:
  - If `kubectl get namespaces` is forbidden, enter known namespaces in the connection profile or type them directly in the topbar **Namespace** box and press **Enter**.
  - Namespaces are **validated (DNS-1123) and access-verified** before being added or saved.
- **Hidden-by-Default Multi-Tab Inspector**:
  - Right-click any resource to open independent, closable tabs for **Describe**, **YAML** (edit & Apply), **Logs**, and **Console**.
  - Closing the last tab automatically hides the inspector.
- **Direct-Typing Pod Console + File Transfer**:
  - Real inline terminal widget (no separate input box or Run button) with persistent working directory (`cd`), `Up`/`Down` history, `Ctrl+C` copy/cancel, `Ctrl+U` kill line, `Ctrl+L` clear, and multi-container input.
  - Built-in **Upload** and **Download** buttons stream files binary-safely into/out of the Pod even over SSH bastions.
- **Compact Logs Viewer**:
  - Presets (`All`, `15m`, `1h`, `6h`, `24h`) plus **Custom…** `HH:mm – HH:mm` time window (`--since-time` + client-side end filter).
  - Tail-lines slider (`50`–`2000`), **Time** (off by default), **Prev**, **Wrap**, live **Follow** (2s polling), and wildcard filter (`*`, `?`).
  - Log preferences persist across sessions in `~/.config/kubebastion/logs_prefs.json`.
- **Dark & Light Themes**:
  - Live sun/moon toggle in the topbar (obsidian/white + crimson accent palette), persisted in `~/.config/kubebastion/ui_prefs.json`.
- **Keyboard Shortcuts**:
  - `Ctrl+K` focus search · `Ctrl+R` / `F5` refresh · `Ctrl+I` toggle inspector · `Ctrl+J` Connections dialog.

## Requirements

- Python 3.10+
- `PySide6` (or `PySide6_Essentials`)
- `PyYAML`
- `paramiko` *(recommended for built-in SSH password auth & tunneling)*

```bash
pip install -r requirements.txt
```

No `pip` access inside your org? See **[WHEEL_LINKS.md](WHEEL_LINKS.md)** for direct `.whl` download links (including all transitive dependencies and SHA-256 checksums) for offline installation.

## Run

```bash
python main.py
```

## Build Windows `.exe` (Optional)

```powershell
pip install pyinstaller
pyinstaller --noconfirm --clean --windowed --name KubeDeck `
  --collect-submodules paramiko `
  --hidden-import PySide6.QtSvg `
  main.py
```

Output: `dist\KubeDeck\KubeDeck.exe`.

## Tests

```bash
python -m unittest discover -s tests -v
```
