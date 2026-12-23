"""Kubeconfig parsing, endpoint extraction, and tunnel URL rewriting."""

from __future__ import annotations

import copy
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse, urlunparse

import yaml


@dataclass
class ClusterEndpoint:
    context_name: str
    cluster_name: str
    server_url: str
    host: str
    port: int
    scheme: str
    namespace: str = "default"
    user_name: str = ""


def parse_kubeconfig(yaml_text: str) -> dict:
    data = yaml.safe_load(yaml_text)
    if not isinstance(data, dict):
        raise ValueError("Invalid kubeconfig: expected a YAML mapping.")
    return data


def list_contexts(config: dict) -> Tuple[str, List[ClusterEndpoint]]:
    current = config.get("current-context") or ""
    clusters_by_name: Dict[str, dict] = {
        c.get("name", ""): c.get("cluster", {}) or {}
        for c in (config.get("clusters") or [])
        if isinstance(c, dict)
    }

    endpoints: List[ClusterEndpoint] = []
    for ctx_entry in config.get("contexts") or []:
        if not isinstance(ctx_entry, dict):
            continue
        ctx_name = ctx_entry.get("name", "")
        ctx_body = ctx_entry.get("context") or {}
        cluster_name = ctx_body.get("cluster", "")
        user_name = ctx_body.get("user", "")
        namespace = ctx_body.get("namespace") or "default"
        cluster_body = clusters_by_name.get(cluster_name, {})
        server_url = cluster_body.get("server", "")
        host, port, scheme = parse_server_url(server_url)
        endpoints.append(
            ClusterEndpoint(
                context_name=ctx_name,
                cluster_name=cluster_name,
                server_url=server_url,
                host=host,
                port=port,
                scheme=scheme,
                namespace=namespace,
                user_name=user_name,
            )
        )
    return current, endpoints


def parse_server_url(server_url: str) -> Tuple[str, int, str]:
    if not server_url:
        return "", 6443, "https"
    parsed = urlparse(server_url)
    scheme = parsed.scheme or "https"
    host = parsed.hostname or ""
    if parsed.port:
        port = parsed.port
    elif scheme == "http":
        port = 80
    else:
        port = 443
    return host, port, scheme


def rewrite_kubeconfig_for_tunnel(
    config: dict,
    context_name: str,
    local_port: int,
    insecure_skip_tls_verify: bool = False,
) -> dict:
    """Return a copy of kubeconfig rewritten to route `context_name` through 127.0.0.1:local_port.

    Preserves TLS verification by setting `tls-server-name` to the original API server
    hostname when not using `insecure-skip-tls-verify`.
    """
    rewritten = copy.deepcopy(config)
    target_cluster_name = ""

    for ctx_entry in rewritten.get("contexts") or []:
        if isinstance(ctx_entry, dict) and ctx_entry.get("name") == context_name:
            target_cluster_name = (ctx_entry.get("context") or {}).get("cluster", "")
            rewritten["current-context"] = context_name
            break

    if not target_cluster_name:
        raise ValueError(f"Context '{context_name}' not found in kubeconfig.")

    for cluster_entry in rewritten.get("clusters") or []:
        if isinstance(cluster_entry, dict) and cluster_entry.get("name") == target_cluster_name:
            cluster_body = cluster_entry.setdefault("cluster", {})
            original_server = cluster_body.get("server", "")
            parsed = urlparse(original_server)
            orig_host = parsed.hostname or ""
            scheme = parsed.scheme or "https"
            new_url = urlunparse((scheme, f"127.0.0.1:{local_port}", parsed.path, "", "", ""))
            cluster_body["server"] = new_url

            if insecure_skip_tls_verify:
                cluster_body.pop("certificate-authority", None)
                cluster_body.pop("certificate-authority-data", None)
                cluster_body.pop("tls-server-name", None)
                cluster_body["insecure-skip-tls-verify"] = True
            elif orig_host and not cluster_body.get("tls-server-name"):
                # Keep CA validation intact while connecting over localhost tunnel.
                cluster_body["tls-server-name"] = orig_host
            break

    return rewritten


def write_temp_kubeconfig(config: dict, prefix: str = "kubebastion_") -> Path:
    """Write a kubeconfig YAML file with restricted permissions and return its path."""
    fd, temp_path = tempfile.mkstemp(prefix=prefix, suffix=".yaml")
    try:
        content = yaml.safe_dump(config, sort_keys=False)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
    except Exception:
        try:
            os.unlink(temp_path)
        except OSError:
            pass
        raise
    try:
        os.chmod(temp_path, 0o600)
    except OSError:
        pass
    return Path(temp_path)
