"""Persistent storage for jump-host connection profiles.

Passwords are never written to disk; only non-secret connection metadata
(host, port, username, key path, remote kubeconfig path, mode, etc.) is saved.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List, Optional


DEFAULT_PROFILES_PATH = Path.home() / ".config" / "kubebastion" / "profiles.json"

# Supported connection modes:
# - "remote_ssh": Run `kubectl --kubeconfig <remote_path>` on the jump host over SSH.
#                 Works even if you don't have local kubectl or if the kubeconfig uses
#                 exec auth plugins / private CAs / internal DNS on the jump host.
# - "ssh_tunnel": Fetch remote kubeconfig from jump host, open an SSH local port-forward
#                 tunnel to the cluster API server, rewrite server URL to 127.0.0.1:<port>
#                 in a temporary kubeconfig, and run local `kubectl` against it.
# - "local":      Use a local kubeconfig file directly (no jump host).
CONNECTION_MODES = ("remote_ssh", "ssh_tunnel", "local")


@dataclass
class ConnectionProfile:
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str = "New Connection"
    mode: str = "remote_ssh"  # "remote_ssh" | "ssh_tunnel" | "local"
    # Jump host SSH settings
    ssh_host: str = ""
    ssh_port: int = 22
    ssh_user: str = ""
    ssh_key_path: str = ""
    use_ssh_agent: bool = True
    proxy_jump: str = ""  # Optional jump host to reach ssh_host (e.g. user@jumphost or user@jumphost:22)
    proxy_jump_key_path: str = ""  # Optional private key for jump host (defaults to ssh_key_path)
    # Kubeconfig settings
    remote_kubeconfig: str = "~/.kube/config"
    local_kubeconfig: str = "~/.kube/config"
    default_context: str = ""
    default_namespace: str = "default"
    # Comma-separated namespaces the user knows they can access when RBAC
    # forbids listing namespaces cluster-wide (e.g. "payments-dev, orders-dev").
    known_namespaces: str = ""
    # Optional kubectl binary override (on jump host for remote_ssh, local for ssh_tunnel)
    kubectl_path: str = "kubectl"

    def parsed_known_namespaces(self) -> List[str]:
        items: List[str] = []
        seen = set()
        for raw in (self.known_namespaces or "").replace(";", ",").replace("\n", ",").split(","):
            ns = raw.strip()
            if ns and ns not in seen:
                seen.add(ns)
                items.append(ns)
        return items
    # Tunnel / connection options
    keepalive_seconds: int = 30
    strict_host_key: bool = False
    insecure_skip_tls_verify: bool = False
    extra_ssh_args: str = ""

    def mode_label(self) -> str:
        return {
            "remote_ssh": "Remote kubectl over SSH",
            "ssh_tunnel": "SSH Tunnel + Local kubectl",
            "local": "Local Kubeconfig (Direct)",
        }.get(self.mode, self.mode)

    def display_target(self) -> str:
        if self.mode == "local":
            return self.local_kubeconfig or "~/.kube/config"
        user_prefix = f"{self.ssh_user}@" if self.ssh_user else ""
        port_suffix = f":{self.ssh_port}" if self.ssh_port and self.ssh_port != 22 else ""
        return f"{user_prefix}{self.ssh_host}{port_suffix}"


class ProfileStore:
    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path) if path else DEFAULT_PROFILES_PATH

    def load(self) -> List[ConnectionProfile]:
        if not self.path.exists():
            return []
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        profiles: List[ConnectionProfile] = []
        valid_fields = set(ConnectionProfile.__dataclass_fields__.keys())
        for item in raw if isinstance(raw, list) else raw.get("profiles", []):
            if not isinstance(item, dict):
                continue
            filtered = {k: v for k, v in item.items() if k in valid_fields}
            profiles.append(ConnectionProfile(**filtered))
        return profiles

    def save(self, profiles: List[ConnectionProfile]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"profiles": [asdict(p) for p in profiles]}
        self.path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def upsert(self, profile: ConnectionProfile) -> List[ConnectionProfile]:
        profiles = self.load()
        for idx, existing in enumerate(profiles):
            if existing.id == profile.id:
                profiles[idx] = profile
                break
        else:
            profiles.append(profile)
        self.save(profiles)
        return profiles

    def delete(self, profile_id: str) -> List[ConnectionProfile]:
        profiles = [p for p in self.load() if p.id != profile_id]
        self.save(profiles)
        return profiles
