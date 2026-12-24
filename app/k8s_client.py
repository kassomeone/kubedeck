"""Unified Kubernetes client supporting Jump Host (remote SSH, SSH tunnel) and Local modes."""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from app.config_store import ConnectionProfile
from app.kubeconfig import (
    ClusterEndpoint,
    list_contexts,
    parse_kubeconfig,
    rewrite_kubeconfig_for_tunnel,
    write_temp_kubeconfig,
)
from app.ssh_tunnel import JumpHostSession


@dataclass
class ResourceSpec:
    key: str
    label: str
    kubectl_type: str
    namespaced: bool
    columns: List[str]


RESOURCE_SPECS: List[ResourceSpec] = [
    ResourceSpec("pods", "Pods", "pods", True, ["Name", "Status", "Ready", "Restarts", "Node", "IP", "Age"]),
    ResourceSpec("deployments", "Deployments", "deployments", True, ["Name", "Ready", "Up-to-date", "Available", "Age"]),
    ResourceSpec("statefulsets", "StatefulSets", "statefulsets", True, ["Name", "Ready", "Service", "Age"]),
    ResourceSpec("daemonsets", "DaemonSets", "daemonsets", True, ["Name", "Desired", "Current", "Ready", "Node Selector", "Age"]),
    ResourceSpec("services", "Services", "services", True, ["Name", "Type", "Cluster IP", "External IP", "Ports", "Age"]),
    ResourceSpec("ingresses", "Ingresses", "ingresses", True, ["Name", "Class", "Hosts", "Address", "Age"]),
    ResourceSpec("configmaps", "ConfigMaps", "configmaps", True, ["Name", "Data Keys", "Age"]),
    ResourceSpec("secrets", "Secrets", "secrets", True, ["Name", "Type", "Data Keys", "Age"]),
    ResourceSpec("events", "Events", "events", True, ["Type", "Reason", "Object", "Message", "Count", "Age"]),
    ResourceSpec("nodes", "Nodes", "nodes", False, ["Name", "Status", "Roles", "Version", "Internal IP", "Age"]),
    ResourceSpec("namespaces", "Namespaces", "namespaces", False, ["Name", "Status", "Age"]),
]

RESOURCE_SPEC_BY_KEY: Dict[str, ResourceSpec] = {s.key: s for s in RESOURCE_SPECS}


def _format_age(timestamp: Optional[str]) -> str:
    if not timestamp:
        return "-"
    try:
        dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        delta = max(0, int((datetime.now(timezone.utc) - dt).total_seconds()))
    except ValueError:
        return "-"
    if delta < 60:
        return f"{delta}s"
    if delta < 3600:
        return f"{delta // 60}m"
    if delta < 86400:
        return f"{delta // 3600}h"
    return f"{delta // 86400}d"


def _extract_row(spec_key: str, item: dict) -> Tuple[str, str, List[str]]:
    """Return (name, namespace, column_values) from a k8s JSON object."""
    meta = item.get("metadata") or {}
    status = item.get("status") or {}
    spec = item.get("spec") or {}
    name = meta.get("name", "-")
    namespace = meta.get("namespace", "")
    age = _format_age(meta.get("creationTimestamp"))

    if spec_key == "pods":
        c_statuses = status.get("containerStatuses") or []
        ready_count = sum(1 for cs in c_statuses if cs.get("ready"))
        total_count = max(len(c_statuses), len(spec.get("containers") or []))
        restarts = sum(int(cs.get("restartCount") or 0) for cs in c_statuses)
        phase = status.get("phase") or "Unknown"
        if meta.get("deletionTimestamp"):
            phase = "Terminating"
        else:
            for cs in c_statuses:
                waiting = (cs.get("state") or {}).get("waiting") or {}
                if waiting.get("reason"):
                    phase = waiting["reason"]
                    break
        return name, namespace, [
            name,
            phase,
            f"{ready_count}/{total_count}",
            str(restarts),
            spec.get("nodeName") or "-",
            status.get("podIP") or "-",
            age,
        ]

    if spec_key == "deployments":
        desired = int(spec.get("replicas") or 0)
        ready = int(status.get("readyReplicas") or 0)
        updated = int(status.get("updatedReplicas") or 0)
        available = int(status.get("availableReplicas") or 0)
        return name, namespace, [name, f"{ready}/{desired}", str(updated), str(available), age]

    if spec_key == "statefulsets":
        desired = int(spec.get("replicas") or 0)
        ready = int(status.get("readyReplicas") or 0)
        return name, namespace, [name, f"{ready}/{desired}", spec.get("serviceName") or "-", age]

    if spec_key == "daemonsets":
        desired = int(status.get("desiredNumberScheduled") or 0)
        current = int(status.get("currentNumberScheduled") or 0)
        ready = int(status.get("numberReady") or 0)
        ns = spec.get("template", {}).get("spec", {}).get("nodeSelector") or {}
        ns_str = ",".join(f"{k}={v}" for k, v in ns.items()) or "<none>"
        return name, namespace, [name, str(desired), str(current), str(ready), ns_str, age]

    if spec_key == "services":
        ports = []
        for p in spec.get("ports") or []:
            port_s = f"{p.get('port', '')}"
            if p.get("nodePort"):
                port_s += f":{p['nodePort']}"
            port_s += f"/{p.get('protocol', 'TCP')}"
            ports.append(port_s)
        ext_ips = list(spec.get("externalIPs") or [])
        for ing in (status.get("loadBalancer") or {}).get("ingress") or []:
            if ing.get("ip"):
                ext_ips.append(ing["ip"])
            elif ing.get("hostname"):
                ext_ips.append(ing["hostname"])
        return name, namespace, [
            name,
            spec.get("type") or "ClusterIP",
            spec.get("clusterIP") or "-",
            ",".join(ext_ips) or "<none>",
            ", ".join(ports) or "-",
            age,
        ]

    if spec_key == "ingresses":
        hosts = [r.get("host", "*") for r in (spec.get("rules") or [])]
        addrs = []
        for ing in (status.get("loadBalancer") or {}).get("ingress") or []:
            addrs.append(ing.get("ip") or ing.get("hostname") or "")
        return name, namespace, [
            name,
            spec.get("ingressClassName") or "-",
            ", ".join(hosts) or "*",
            ", ".join(a for a in addrs if a) or "-",
            age,
        ]

    if spec_key in ("configmaps", "secrets"):
        keys = len((item.get("data") or {}).keys())
        if spec_key == "configmaps":
            return name, namespace, [name, str(keys), age]
        return name, namespace, [name, item.get("type") or "Opaque", str(keys), age]

    if spec_key == "events":
        involved = item.get("involvedObject") or {}
        obj_str = f"{involved.get('kind', '')}/{involved.get('name', '')}".strip("/")
        ev_age = _format_age(item.get("lastTimestamp") or item.get("eventTime") or meta.get("creationTimestamp"))
        return name, namespace, [
            item.get("type") or "Normal",
            item.get("reason") or "-",
            obj_str or "-",
            (item.get("message") or "").replace("\n", " "),
            str(item.get("count") or 1),
            ev_age,
        ]

    if spec_key == "nodes":
        conds = status.get("conditions") or []
        node_status = "Unknown"
        for c in conds:
            if c.get("type") == "Ready":
                node_status = "Ready" if c.get("status") == "True" else "NotReady"
                break
        if spec.get("unschedulable"):
            node_status += ",SchedulingDisabled"
        roles = [
            k.replace("node-role.kubernetes.io/", "")
            for k in (meta.get("labels") or {})
            if k.startswith("node-role.kubernetes.io/")
        ]
        node_info = status.get("nodeInfo") or {}
        internal_ip = "-"
        for addr in status.get("addresses") or []:
            if addr.get("type") == "InternalIP":
                internal_ip = addr.get("address", "-")
                break
        return name, namespace, [
            name,
            node_status,
            ",".join(roles) or "<none>",
            node_info.get("kubeletVersion") or "-",
            internal_ip,
            age,
        ]

    if spec_key == "namespaces":
        return name, "", [name, status.get("phase") or "Active", age]

    return name, namespace, [name, age]


def _quote_remote_kubeconfig(path: str) -> str:
    if path.startswith("~/"):
        return f'"$HOME/"{shlex.quote(path[2:])}'
    return shlex.quote(path)


class K8sClient:
    """Unified Kubernetes client backed by a jump host (SSH remote / SSH tunnel) or local kubeconfig."""

    def __init__(self) -> None:
        self.profile: Optional[ConnectionProfile] = None
        self.ssh: Optional[JumpHostSession] = None
        self.raw_kubeconfig: Optional[dict] = None
        self.contexts: List[ClusterEndpoint] = []
        self.current_context: str = ""
        self.temp_kubeconfig_path: Optional[Path] = None
        self.tunnel_info: str = ""
        # Cache services per namespace for 45s to avoid repeated SSH round-trips
        self._svc_cache: Dict[str, Tuple[float, List[dict]]] = {}
        self._svc_cache_ttl = 45.0

    def invalidate_caches(self) -> None:
        self._svc_cache.clear()

    @property
    def is_connected(self) -> bool:
        if self.profile is None:
            return False
        if self.profile.mode in ("remote_ssh", "ssh_tunnel"):
            return bool(self.ssh and self.ssh.is_connected)
        return bool(self.raw_kubeconfig is not None)

    def connect(
        self,
        profile: ConnectionProfile,
        password: Optional[str] = None,
        key_passphrase: Optional[str] = None,
        jump_password: Optional[str] = None,
    ) -> Tuple[str, List[ClusterEndpoint]]:
        self.disconnect()
        self.profile = profile

        if profile.mode == "local":
            kc_path = Path(os.path.expanduser(profile.local_kubeconfig or "~/.kube/config"))
            if not kc_path.exists():
                raise FileNotFoundError(f"Local kubeconfig not found: {kc_path}")
            yaml_text = kc_path.read_text(encoding="utf-8")
            self.raw_kubeconfig = parse_kubeconfig(yaml_text)
            curr, eps = list_contexts(self.raw_kubeconfig)
            self.contexts = eps
            self.current_context = self._pick_context(profile.default_context, curr, eps)
            self.tunnel_info = f"Local: {kc_path}"
            return self.current_context, eps

        # SSH modes ("remote_ssh" or "ssh_tunnel"), supporting optional 2-hop jump host
        ssh = JumpHostSession(
            profile,
            password=password,
            key_passphrase=key_passphrase,
            jump_password=jump_password,
        )
        ssh.connect()
        self.ssh = ssh

        try:
            remote_path = profile.remote_kubeconfig.strip() or "~/.kube/config"
            yaml_text = ssh.fetch_remote_file(remote_path)
            self.raw_kubeconfig = parse_kubeconfig(yaml_text)
            curr, eps = list_contexts(self.raw_kubeconfig)
            self.contexts = eps
            self.current_context = self._pick_context(profile.default_context, curr, eps)

            if profile.mode == "ssh_tunnel":
                self._setup_tunnel_for_context(self.current_context)
            else:
                self.tunnel_info = f"Remote SSH ({ssh.backend}) → {profile.display_target()} [{remote_path}]"

            return self.current_context, eps
        except Exception:
            self.disconnect()
            raise

    @staticmethod
    def _pick_context(preferred: str, current: str, endpoints: List[ClusterEndpoint]) -> str:
        names = [e.context_name for e in endpoints]
        if preferred and preferred in names:
            return preferred
        if current and current in names:
            return current
        return names[0] if names else ""

    def _endpoint_for(self, context_name: str) -> Optional[ClusterEndpoint]:
        for ep in self.contexts:
            if ep.context_name == context_name:
                return ep
        return None

    def _setup_tunnel_for_context(self, context_name: str) -> None:
        assert self.ssh is not None and self.raw_kubeconfig is not None and self.profile is not None
        ep = self._endpoint_for(context_name)
        if not ep or not ep.host:
            raise ValueError(f"Could not determine API server endpoint for context '{context_name}'.")
        local_port = self.ssh.start_tunnel(ep.host, ep.port)
        rewritten = rewrite_kubeconfig_for_tunnel(
            self.raw_kubeconfig,
            context_name,
            local_port,
            insecure_skip_tls_verify=self.profile.insecure_skip_tls_verify,
        )
        self._cleanup_temp_kubeconfig()
        self.temp_kubeconfig_path = write_temp_kubeconfig(rewritten)
        self.tunnel_info = (
            f"Tunnel ({self.ssh.backend}): 127.0.0.1:{local_port} → {ep.host}:{ep.port} "
            f"via {self.profile.display_target()}"
        )

    def switch_context(self, context_name: str) -> None:
        if not self.is_connected or self.profile is None:
            raise RuntimeError("Not connected.")
        self.current_context = context_name
        if self.profile.mode == "ssh_tunnel":
            self._setup_tunnel_for_context(context_name)

    def _cleanup_temp_kubeconfig(self) -> None:
        if self.temp_kubeconfig_path and self.temp_kubeconfig_path.exists():
            try:
                self.temp_kubeconfig_path.unlink()
            except OSError:
                pass
        self.temp_kubeconfig_path = None

    def disconnect(self) -> None:
        self._cleanup_temp_kubeconfig()
        if self.ssh is not None:
            self.ssh.close()
            self.ssh = None
        self.raw_kubeconfig = None
        self.contexts = []
        self.current_context = ""
        self.tunnel_info = ""
        self.invalidate_caches()

    def _build_remote_kubectl_cmd(self, args: List[str]) -> str:
        assert self.profile is not None
        kubectl_bin = shlex.quote(self.profile.kubectl_path.strip() or "kubectl")
        kc_quoted = _quote_remote_kubeconfig(self.profile.remote_kubeconfig.strip() or "~/.kube/config")
        parts = [kubectl_bin, "--kubeconfig", kc_quoted]
        if self.current_context:
            parts.extend(["--context", shlex.quote(self.current_context)])
        parts.extend(shlex.quote(a) for a in args)
        return " ".join(parts)

    def run_kubectl(self, args: List[str], timeout: int = 30, stdin_text: Optional[str] = None) -> Tuple[int, str, str]:
        if self.profile is None:
            raise RuntimeError("Not connected to any jump host or cluster.")

        if self.profile.mode == "remote_ssh":
            if self.ssh is None:
                raise RuntimeError("SSH session is not connected.")
            cmd = self._build_remote_kubectl_cmd(args)
            if stdin_text is not None:
                # Safely pass stdin via heredoc marker
                marker = "KUBEBASTION_EOF_7F9C"
                while marker in stdin_text:
                    marker += "X"
                cmd = f"{cmd} <<'{marker}'\n{stdin_text}\n{marker}"
            return self.ssh.run_command(cmd, timeout=timeout)

        # Local execution (either direct local kubeconfig or rewritten temp tunnel kubeconfig)
        kubectl_bin = self.profile.kubectl_path.strip() or "kubectl"
        if self.profile.mode == "ssh_tunnel":
            if not self.temp_kubeconfig_path:
                raise RuntimeError("Tunnel kubeconfig is not initialized.")
            kc_path = str(self.temp_kubeconfig_path)
        else:
            kc_path = os.path.expanduser(self.profile.local_kubeconfig or "~/.kube/config")

        cmd_list = [kubectl_bin, "--kubeconfig", kc_path]
        if self.current_context:
            cmd_list.extend(["--context", self.current_context])
        cmd_list.extend(args)

        creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        proc = subprocess.run(
            cmd_list,
            input=stdin_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=creationflags,
        )
        return proc.returncode, proc.stdout, proc.stderr

    def run_kubectl_bytes(
        self,
        args: List[str],
        timeout: int = 120,
        stdin_bytes: Optional[bytes] = None,
    ) -> Tuple[int, bytes, str]:
        """Run kubectl with binary-safe stdin/stdout (used for streaming upload/download)."""
        if self.profile is None:
            raise RuntimeError("Not connected to any cluster.")

        if self.profile.mode == "remote_ssh":
            if self.ssh is None:
                raise RuntimeError("SSH session is not connected.")
            cmd = self._build_remote_kubectl_cmd(args)
            return self.ssh.run_command_bytes(cmd, stdin_bytes=stdin_bytes, timeout=timeout)

        kubectl_bin = self.profile.kubectl_path.strip() or "kubectl"
        if self.profile.mode == "ssh_tunnel":
            if not self.temp_kubeconfig_path:
                raise RuntimeError("Tunnel kubeconfig is not initialized.")
            kc_path = str(self.temp_kubeconfig_path)
        else:
            kc_path = os.path.expanduser(self.profile.local_kubeconfig or "~/.kube/config")

        cmd_list = [kubectl_bin, "--kubeconfig", kc_path]
        if self.current_context:
            cmd_list.extend(["--context", self.current_context])
        cmd_list.extend(args)

        creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        proc = subprocess.run(
            cmd_list,
            input=stdin_bytes,
            capture_output=True,
            timeout=timeout,
            creationflags=creationflags,
        )
        return proc.returncode, proc.stdout, proc.stderr.decode("utf-8", errors="replace")

    def exec_console_command(
        self,
        pod_name: str,
        namespace: str,
        command: str,
        cwd: str = "/",
        container: str = "",
    ) -> Tuple[str, str, int]:
        """Run a shell command in a Pod while preserving `cwd`.

        Returns (output_text, new_cwd, exit_code).
        """
        marker = "__KB_CWD_MARKER_9X4F__"
        quoted_cwd = shlex.quote(cwd or "/")
        wrapped = (
            f"cd {quoted_cwd} 2>/dev/null || cd /; "
            f"{{ {command} ; }}; "
            f"__kb_rc=$?; "
            f'printf "\\n{marker}:%s:%s\\n" "$PWD" "$__kb_rc"'
        )
        args = ["exec", pod_name]
        if namespace:
            args.extend(["-n", namespace])
        if container:
            args.extend(["-c", container])
        args.extend(["--", "sh", "-c", wrapped])
        code, out, err = self.run_kubectl(args, timeout=45)
        new_cwd = cwd or "/"
        exit_code = code
        output_text = out
        if marker in out:
            head, tail = out.rsplit(f"\n{marker}:", 1)
            output_text = head
            meta_line = tail.strip().splitlines()[0] if tail.strip() else ""
            if ":" in meta_line:
                parsed_cwd, parsed_rc = meta_line.rsplit(":", 1)
                if parsed_cwd:
                    new_cwd = parsed_cwd
                try:
                    exit_code = int(parsed_rc)
                except ValueError:
                    pass
        if err:
            output_text = (output_text + ("\n" if output_text else "") + err).rstrip()
        return output_text, new_cwd, exit_code

    def upload_file_to_pod(
        self,
        pod_name: str,
        namespace: str,
        local_path: str,
        remote_path: str,
        container: str = "",
    ) -> int:
        """Stream a local file directly into the Pod (works over SSH bastion too)."""
        src = Path(local_path)
        if not src.is_file():
            raise FileNotFoundError(f"Local file not found: {local_path}")
        data = src.read_bytes()
        quoted_remote = shlex.quote(remote_path)
        args = ["exec", "-i", pod_name]
        if namespace:
            args.extend(["-n", namespace])
        if container:
            args.extend(["-c", container])
        args.extend(["--", "sh", "-c", f"cat > {quoted_remote}"])
        code, _out, err = self.run_kubectl_bytes(args, stdin_bytes=data, timeout=180)
        if code != 0:
            raise RuntimeError(err.strip() or f"Upload failed (exit code {code}).")
        return len(data)

    def download_file_from_pod(
        self,
        pod_name: str,
        namespace: str,
        remote_path: str,
        local_path: str,
        container: str = "",
    ) -> int:
        """Stream a file out of the Pod and write it to `local_path`."""
        quoted_remote = shlex.quote(remote_path)
        args = ["exec", pod_name]
        if namespace:
            args.extend(["-n", namespace])
        if container:
            args.extend(["-c", container])
        args.extend(["--", "sh", "-c", f"cat {quoted_remote}"])
        code, data, err = self.run_kubectl_bytes(args, stdin_bytes=None, timeout=180)
        if code != 0:
            raise RuntimeError(err.strip() or f"Download failed (exit code {code}).")
        dst = Path(local_path)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
        return len(data)

    def list_namespaces(self) -> List[str]:
        code, out, err = self.run_kubectl(["get", "namespaces", "-o", "jsonpath={.items[*].metadata.name}"])
        if code != 0:
            raise RuntimeError(err.strip() or out.strip() or "Failed to list namespaces.")
        return sorted(ns for ns in out.split() if ns)

    def verify_namespace_access(self, namespace: str) -> Tuple[bool, str]:
        """Validate namespace format and verify the user can read resources in it."""
        import re

        ns = (namespace or "").strip()
        if not ns:
            return False, "Namespace cannot be empty."
        if len(ns) > 63 or not re.match(r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$", ns):
            return (
                False,
                f"'{ns}' is not a valid Kubernetes namespace name (lowercase letters, digits, and '-').",
            )
        code, out, err = self.run_kubectl(["get", "pods", "-n", ns, "--limit=1", "-o", "name"], timeout=15)
        if code == 0:
            return True, ""
        # Some older kubectl/servers reject --limit; fall back to a plain list check.
        err_text = (err or out or "").strip()
        if "unknown flag" in err_text.lower() or "limit" in err_text.lower():
            code, out, err = self.run_kubectl(["get", "pods", "-n", ns, "-o", "name"], timeout=15)
            if code == 0:
                return True, ""
            err_text = (err or out or "").strip()
        return False, err_text or f"No access to namespace '{ns}'."

    def list_resources(self, spec_key: str, namespace: str) -> List[Tuple[str, str, List[str]]]:
        spec = RESOURCE_SPEC_BY_KEY[spec_key]
        args = ["get", spec.kubectl_type, "-o", "json"]
        if spec.namespaced:
            if namespace == "__all__":
                args.append("-A")
            elif namespace:
                args.extend(["-n", namespace])
        code, out, err = self.run_kubectl(args)
        if code != 0:
            raise RuntimeError(err.strip() or out.strip() or f"Failed to list {spec.label}.")
        payload = json.loads(out)
        items = payload.get("items") or []
        return [_extract_row(spec_key, item) for item in items]

    def describe_resource(self, spec_key: str, name: str, namespace: str) -> str:
        spec = RESOURCE_SPEC_BY_KEY[spec_key]
        args = ["describe", spec.kubectl_type, name]
        if spec.namespaced and namespace:
            args.extend(["-n", namespace])
        code, out, err = self.run_kubectl(args)
        if code != 0:
            raise RuntimeError(err.strip() or out.strip() or "Describe failed.")
        return out

    def get_yaml(self, spec_key: str, name: str, namespace: str) -> str:
        spec = RESOURCE_SPEC_BY_KEY[spec_key]
        args = ["get", spec.kubectl_type, name, "-o", "yaml"]
        if spec.namespaced and namespace:
            args.extend(["-n", namespace])
        code, out, err = self.run_kubectl(args)
        if code != 0:
            raise RuntimeError(err.strip() or out.strip() or "Failed to fetch YAML.")
        return out

    def apply_yaml(self, yaml_text: str) -> str:
        code, out, err = self.run_kubectl(["apply", "-f", "-"], stdin_text=yaml_text)
        if code != 0:
            raise RuntimeError(err.strip() or out.strip() or "Apply failed.")
        return out.strip() or "Applied."

    def get_logs(
        self,
        pod_name: str,
        namespace: str,
        tail: int = 300,
        container: str = "",
        previous: bool = False,
        since: str = "",
        since_time: str = "",
        timestamps: bool = False,
    ) -> str:
        args = ["logs", pod_name]
        if since_time:
            # When querying a specific time window, fetch starting from since_time
            # without truncating early by --tail.
            args.append(f"--since-time={since_time}")
        else:
            args.append(f"--tail={tail}")
            if since:
                args.append(f"--since={since}")
        if namespace:
            args.extend(["-n", namespace])
        if container:
            args.extend(["-c", container])
        if previous:
            args.append("--previous")
        if timestamps or since_time:
            args.append("--timestamps")
        code, out, err = self.run_kubectl(args, timeout=30)
        if code != 0:
            raise RuntimeError(err.strip() or out.strip() or "Failed to fetch logs.")
        return out

    def exec_command(self, pod_name: str, namespace: str, command: str, container: str = "") -> str:
        args = ["exec", pod_name]
        if namespace:
            args.extend(["-n", namespace])
        if container:
            args.extend(["-c", container])
        args.extend(["--", "sh", "-c", command])
        code, out, err = self.run_kubectl(args, timeout=30)
        combined = out + (("\n" + err) if err else "")
        if code != 0:
            raise RuntimeError(combined.strip() or f"Command exited with code {code}.")
        return combined

    def delete_resource(self, spec_key: str, name: str, namespace: str) -> str:
        spec = RESOURCE_SPEC_BY_KEY[spec_key]
        args = ["delete", spec.kubectl_type, name]
        if spec.namespaced and namespace:
            args.extend(["-n", namespace])
        code, out, err = self.run_kubectl(args)
        if code != 0:
            raise RuntimeError(err.strip() or out.strip() or "Delete failed.")
        return out.strip() or "Deleted."

    def scale_deployment(self, name: str, namespace: str, replicas: int) -> str:
        args = ["scale", "deployment", name, f"--replicas={replicas}"]
        if namespace:
            args.extend(["-n", namespace])
        code, out, err = self.run_kubectl(args)
        if code != 0:
            raise RuntimeError(err.strip() or out.strip() or "Scale failed.")
        return out.strip() or "Scaled."

    def rollout_restart(self, spec_key: str, name: str, namespace: str) -> str:
        spec = RESOURCE_SPEC_BY_KEY[spec_key]
        args = ["rollout", "restart", spec.kubectl_type, name]
        if namespace:
            args.extend(["-n", namespace])
        code, out, err = self.run_kubectl(args)
        if code != 0:
            raise RuntimeError(err.strip() or out.strip() or "Rollout restart failed.")
        return out.strip() or "Restart triggered."

    def get_resource_json(self, spec_key: str, name: str, namespace: str) -> dict:
        spec = RESOURCE_SPEC_BY_KEY[spec_key]
        args = ["get", spec.kubectl_type, name, "-o", "json"]
        if spec.namespaced and namespace:
            args.extend(["-n", namespace])
        code, out, err = self.run_kubectl(args)
        if code != 0:
            raise RuntimeError(err.strip() or out.strip() or "Failed to fetch resource details.")
        return json.loads(out)

    def get_resource_events(self, spec_key: str, name: str, namespace: str) -> List[dict]:
        spec = RESOURCE_SPEC_BY_KEY[spec_key]
        args = [
            "get",
            "events",
            f"--field-selector=involvedObject.name={name}",
            "-o",
            "json",
        ]
        if spec.namespaced and namespace:
            args.extend(["-n", namespace])
        code, out, _err = self.run_kubectl(args, timeout=20)
        if code != 0 or not out.strip():
            return []
        try:
            items = json.loads(out).get("items", []) or []
        except json.JSONDecodeError:
            return []
        items.sort(
            key=lambda ev: ev.get("lastTimestamp")
            or ev.get("eventTime")
            or ev.get("metadata", {}).get("creationTimestamp")
            or "",
            reverse=True,
        )
        return items

    def get_matching_services(self, labels: dict, namespace: str) -> List[dict]:
        if not labels or not namespace:
            return []
        now = time.monotonic()
        cached = self._svc_cache.get(namespace)
        if cached and (now - cached[0]) < self._svc_cache_ttl:
            items = cached[1]
        else:
            args = ["get", "services", "-n", namespace, "-o", "json"]
            code, out, _err = self.run_kubectl(args, timeout=20)
            if code != 0 or not out.strip():
                return []
            try:
                items = json.loads(out).get("items", []) or []
            except json.JSONDecodeError:
                return []
            self._svc_cache[namespace] = (now, items)
        matched: List[dict] = []
        for svc in items:
            selector = (svc.get("spec") or {}).get("selector") or {}
            if selector and all(labels.get(k) == v for k, v in selector.items()):
                matched.append(svc)
        return matched

    def get_resource_enrichment(self, spec_key: str, name: str, namespace: str, obj: dict) -> dict:
        """Fetch events and (cached) matching services after primary resource JSON is rendered."""
        events = self.get_resource_events(spec_key, name, namespace)
        services: List[dict] = []
        if spec_key == "pods":
            labels = (obj.get("metadata") or {}).get("labels") or {}
            services = self.get_matching_services(labels, namespace)
        elif spec_key in ("deployments", "statefulsets", "daemonsets"):
            pod_labels = (
                ((obj.get("spec") or {}).get("template") or {}).get("metadata") or {}
            ).get("labels") or {}
            services = self.get_matching_services(pod_labels, namespace)
        return {"events": events, "services": services}

    def get_resource_details(self, spec_key: str, name: str, namespace: str) -> dict:
        """Fetch structured JSON, related events, and matching services for the inspector sidebar."""
        obj = self.get_resource_json(spec_key, name, namespace)
        events = self.get_resource_events(spec_key, name, namespace)
        services: List[dict] = []
        if spec_key == "pods":
            labels = (obj.get("metadata") or {}).get("labels") or {}
            services = self.get_matching_services(labels, namespace)
        elif spec_key in ("deployments", "statefulsets", "daemonsets"):
            pod_labels = (
                ((obj.get("spec") or {}).get("template") or {}).get("metadata") or {}
            ).get("labels") or {}
            services = self.get_matching_services(pod_labels, namespace)
        return {"object": obj, "events": events, "services": services}
