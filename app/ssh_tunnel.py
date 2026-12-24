"""SSH jump host (bastion) session and local port-forward tunnel manager.

Supports two backends:
1. Paramiko (pure Python, supports password/key/agent auth & in-process port forwarding)
2. System OpenSSH (`ssh`) CLI fallback (supports ~/.ssh/config, ProxyJump, FIDO2 keys)
"""

from __future__ import annotations

import os
import select
import shlex
import shutil
import socket
import socketserver
import subprocess
import threading
import time
from pathlib import Path
from typing import List, Optional, Tuple

from app.config_store import ConnectionProfile

try:
    import paramiko  # type: ignore

    HAS_PARAMIKO = True
except ImportError:
    paramiko = None  # type: ignore
    HAS_PARAMIKO = False


def find_free_local_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def parse_jump_spec(spec: str, default_user: str = "") -> Tuple[str, str, int]:
    """Parse a jump host string like 'user@host:2222', 'user@host', or 'host' into (user, host, port)."""
    s = (spec or "").strip()
    user = default_user
    port = 22
    if "@" in s:
        user, s = s.rsplit("@", 1)
    if ":" in s and not s.startswith("["):
        host_part, port_part = s.rsplit(":", 1)
        if port_part.isdigit():
            s = host_part
            port = int(port_part)
    elif s.startswith("[") and "]:" in s:
        host_part, port_part = s.rsplit("]:", 1)
        s = host_part.lstrip("[")
        if port_part.isdigit():
            port = int(port_part)
    return user.strip(), s.strip(), port


class _ForwardServer(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, bind_addr, handler_cls, transport, remote_host: str, remote_port: int):
        self.transport = transport
        self.remote_host = remote_host
        self.remote_port = remote_port
        super().__init__(bind_addr, handler_cls)


class _ForwardHandler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        server: _ForwardServer = self.server  # type: ignore[assignment]
        try:
            chan = server.transport.open_channel(
                "direct-tcpip",
                (server.remote_host, server.remote_port),
                self.request.getpeername(),
            )
        except Exception:
            return
        if chan is None:
            return
        try:
            while True:
                rlist, _, _ = select.select([self.request, chan], [], [], 1.0)
                if self.request in rlist:
                    data = self.request.recv(16384)
                    if not data:
                        break
                    chan.sendall(data)
                if chan in rlist:
                    data = chan.recv(16384)
                    if not data:
                        break
                    self.request.sendall(data)
        except OSError:
            pass
        finally:
            try:
                chan.close()
            except Exception:
                pass
            try:
                self.request.close()
            except Exception:
                pass


class JumpHostSession:
    """Manages an SSH connection to a jump host, remote command execution, and port forwarding."""

    def __init__(
        self,
        profile: ConnectionProfile,
        password: Optional[str] = None,
        key_passphrase: Optional[str] = None,
        jump_password: Optional[str] = None,
        prefer_openssh: bool = False,
    ) -> None:
        self.profile = profile
        self.password = password
        self.key_passphrase = key_passphrase
        self.jump_password = jump_password
        self.prefer_openssh = prefer_openssh

        self._client = None  # paramiko.SSHClient (target server)
        self._jump_client = None  # paramiko.SSHClient (optional jump host hop)
        self._forward_server: Optional[_ForwardServer] = None
        self._forward_thread: Optional[threading.Thread] = None
        self._openssh_tunnel_proc: Optional[subprocess.Popen] = None
        self.local_port: Optional[int] = None
        self.backend: str = ""
        self._lock = threading.RLock()

    @property
    def is_connected(self) -> bool:
        if self.backend.startswith("paramiko") and self._client is not None:
            transport = self._client.get_transport()
            return bool(transport and transport.is_active())
        if self.backend == "openssh":
            return True
        return False

    def connect(self) -> None:
        if not self.profile.ssh_host:
            raise ValueError("Target server SSH address is required.")

        # Use Paramiko natively for both single-hop and 2-hop (jump host -> target server)
        # whenever installed, unless the user explicitly passes extra_ssh_args or prefers OpenSSH.
        must_use_openssh = (
            self.prefer_openssh
            or not HAS_PARAMIKO
            or bool(self.profile.extra_ssh_args.strip())
        )
        if must_use_openssh:
            if not shutil.which("ssh"):
                raise RuntimeError(
                    "Neither 'paramiko' nor the system 'ssh' binary is available. "
                    "Install paramiko or ensure OpenSSH is on PATH."
                )
            self.backend = "openssh"
            code, out, err = self.run_command("echo KUBEBASTION_OK", timeout=20)
            if code != 0 or "KUBEBASTION_OK" not in out:
                raise RuntimeError(f"OpenSSH connection failed: {err.strip() or out.strip()}")
            return

        self._connect_paramiko()

    def _make_paramiko_client(self):
        assert paramiko is not None
        client = paramiko.SSHClient()
        client.load_system_host_keys()
        if self.profile.strict_host_key:
            client.set_missing_host_key_policy(paramiko.RejectPolicy())
        else:
            client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        return client

    def _load_pkey(self, key_path: str, passphrase: Optional[str]):
        """Try loading a private key across Ed25519, RSA, and ECDSA formats."""
        assert paramiko is not None
        expanded = os.path.expanduser(key_path)
        last_exc: Optional[Exception] = None
        for cls_name in ("Ed25519Key", "RSAKey", "ECDSAKey"):
            cls = getattr(paramiko, cls_name, None)
            if cls is None:
                continue
            try:
                return cls.from_private_key_file(expanded, password=passphrase or None)
            except Exception as exc:
                last_exc = exc
        if last_exc is not None:
            raise last_exc
        raise ValueError(f"Unsupported key format: {expanded}")

    def _connect_hop(
        self,
        host: str,
        port: int,
        user: str,
        key_path: str,
        password: Optional[str],
        label: str,
        sock_factory=None,
    ):
        """Connect one SSH hop, gracefully trying publickey -> password -> keyboard-interactive.

        Accepts an optional `sock_factory` callable so each auth retry over a jump host
        gets a fresh `direct-tcpip` channel if the previous attempt closed it.
        """
        assert paramiko is not None
        has_key = bool(key_path and key_path.strip())
        pkey = None
        if has_key:
            try:
                pkey = self._load_pkey(key_path.strip(), self.key_passphrase)
            except Exception as exc:
                if not password:
                    raise RuntimeError(f"{label} ({host}:{port}) could not load key '{key_path}': {exc}") from exc

        def _make_kwargs():
            kw = {
                "hostname": host,
                "port": port,
                "timeout": 20,
                "allow_agent": False,
                "look_for_keys": False,
            }
            if sock_factory is not None:
                kw["sock"] = sock_factory()
            if user:
                kw["username"] = user
            return kw

        errors: List[str] = []

        # Attempt 1: explicit private key (if loaded)
        if pkey is not None:
            client = self._make_paramiko_client()
            try:
                client.connect(**_make_kwargs(), pkey=pkey)
                return client
            except Exception as exc:
                errors.append(f"key: {exc}")
                try:
                    client.close()
                except Exception:
                    pass

        # Attempt 2: password auth (if provided)
        if password:
            client = self._make_paramiko_client()
            try:
                client.connect(**_make_kwargs(), password=password)
                return client
            except Exception as exc:
                errors.append(f"password: {exc}")
                try:
                    client.close()
                except Exception:
                    pass

            # Attempt 3: PAM / AD keyboard-interactive auth using the same password
            transport = None
            try:
                if sock_factory is not None:
                    transport = paramiko.Transport(sock_factory())
                else:
                    raw_sock = socket.create_connection((host, port), timeout=20)
                    transport = paramiko.Transport(raw_sock)
                transport.start_client(timeout=20)

                def _kbd_handler(_title, _instructions, prompt_list):
                    return [password for _prompt, _echo in prompt_list]

                transport.auth_interactive(user or "", _kbd_handler)
                if transport.is_authenticated():
                    client = self._make_paramiko_client()
                    client._transport = transport
                    return client
                transport.close()
            except Exception as exc:
                errors.append(f"keyboard-interactive: {exc}")
                if transport is not None:
                    try:
                        transport.close()
                    except Exception:
                        pass

        # Attempt 4: fallback to SSH agent / default keys if neither succeeded
        if not has_key and not password:
            client = self._make_paramiko_client()
            try:
                kw = _make_kwargs()
                kw["allow_agent"] = bool(self.profile.use_ssh_agent)
                kw["look_for_keys"] = True
                client.connect(**kw)
                return client
            except Exception as exc:
                errors.append(f"agent/default-keys: {exc}")
                try:
                    client.close()
                except Exception:
                    pass

        detail = "; ".join(errors) if errors else "No authentication method available"
        raise RuntimeError(f"{label} ({host}:{port}) connection failed: {detail}")

    def _connect_paramiko(self) -> None:
        assert paramiko is not None
        jump_client = None
        sock_factory = None
        target_host = self.profile.ssh_host.strip()
        target_port = int(self.profile.ssh_port or 22)

        try:
            # Optional Hop 1: connect to Jump Host first, then tunnel TCP to Target Server
            if self.profile.proxy_jump.strip():
                j_user, j_host, j_port = parse_jump_spec(
                    self.profile.proxy_jump,
                    default_user=self.profile.ssh_user,
                )
                if not j_host:
                    raise ValueError("Jump host address is invalid.")
                j_key = self.profile.proxy_jump_key_path.strip() or self.profile.ssh_key_path.strip()
                j_pw = self.jump_password if self.jump_password is not None else self.password
                jump_client = self._connect_hop(
                    j_host,
                    j_port,
                    j_user,
                    j_key,
                    j_pw,
                    label="Jump host",
                )

                j_transport = jump_client.get_transport()
                if j_transport is None or not j_transport.is_active():
                    raise RuntimeError(f"Jump host ({j_host}:{j_port}) transport is not active.")
                if self.profile.keepalive_seconds > 0:
                    j_transport.set_keepalive(int(self.profile.keepalive_seconds))

                def _open_target_channel():
                    try:
                        return j_transport.open_channel(
                            "direct-tcpip",
                            (target_host, target_port),
                            ("127.0.0.1", 0),
                        )
                    except Exception as exc:
                        raise RuntimeError(
                            f"Jump host connected, but failed to reach target server "
                            f"({target_host}:{target_port}): {exc}"
                        ) from exc

                sock_factory = _open_target_channel

            # Hop 2 (or direct Hop 1 if no jump host): connect to Target Server
            client = self._connect_hop(
                target_host,
                target_port,
                self.profile.ssh_user,
                self.profile.ssh_key_path.strip(),
                self.password,
                label="Target server",
                sock_factory=sock_factory,
            )

            transport = client.get_transport()
            if transport and self.profile.keepalive_seconds > 0:
                transport.set_keepalive(int(self.profile.keepalive_seconds))

            self._jump_client = jump_client
            self._client = client
            self.backend = "paramiko-2hop" if jump_client is not None else "paramiko"
        except Exception:
            if jump_client is not None:
                try:
                    jump_client.close()
                except Exception:
                    pass
            raise

    def _base_ssh_args(self) -> List[str]:
        args = ["ssh", "-T"]
        if not self.profile.strict_host_key:
            args.extend(["-o", "StrictHostKeyChecking=accept-new"])
        if self.profile.keepalive_seconds > 0:
            args.extend(["-o", f"ServerAliveInterval={int(self.profile.keepalive_seconds)}"])
        args.extend(["-o", "BatchMode=yes"])
        args.extend(["-o", "ConnectTimeout=15"])
        if self.profile.ssh_port and int(self.profile.ssh_port) != 22:
            args.extend(["-p", str(int(self.profile.ssh_port))])
        if self.profile.ssh_key_path:
            args.extend(["-i", os.path.expanduser(self.profile.ssh_key_path)])
        if self.profile.proxy_jump.strip():
            args.extend(["-J", self.profile.proxy_jump.strip()])
        if self.profile.extra_ssh_args.strip():
            args.extend(shlex.split(self.profile.extra_ssh_args.strip()))
        return args

    def _ssh_target(self) -> str:
        if self.profile.ssh_user:
            return f"{self.profile.ssh_user}@{self.profile.ssh_host}"
        return self.profile.ssh_host

    def run_command(self, remote_cmd: str, timeout: int = 30) -> Tuple[int, str, str]:
        with self._lock:
            if self.backend.startswith("paramiko"):
                if self._client is None:
                    raise RuntimeError("SSH session is not connected.")
                _, stdout, stderr = self._client.exec_command(remote_cmd, timeout=timeout)
                stdout.channel.settimeout(timeout)
                out = stdout.read().decode("utf-8", errors="replace")
                err = stderr.read().decode("utf-8", errors="replace")
                exit_code = stdout.channel.recv_exit_status()
                return exit_code, out, err

            if self.backend == "openssh":
                cmd = self._base_ssh_args() + [self._ssh_target(), remote_cmd]
                creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=timeout,
                    creationflags=creationflags,
                )
                return proc.returncode, proc.stdout, proc.stderr

            raise RuntimeError("SSH session is not connected.")

    def run_command_bytes(
        self,
        remote_cmd: str,
        stdin_bytes: Optional[bytes] = None,
        timeout: int = 120,
    ) -> Tuple[int, bytes, str]:
        """Execute a remote command with binary-safe stdin/stdout (for pod file upload/download)."""
        with self._lock:
            if self.backend.startswith("paramiko"):
                if self._client is None:
                    raise RuntimeError("SSH session is not connected.")
                stdin, stdout, stderr = self._client.exec_command(remote_cmd, timeout=timeout)
                stdout.channel.settimeout(timeout)
                if stdin_bytes is not None:
                    stdin.write(stdin_bytes)
                    stdin.flush()
                stdin.channel.shutdown_write()
                out = stdout.read()
                err = stderr.read().decode("utf-8", errors="replace")
                exit_code = stdout.channel.recv_exit_status()
                return exit_code, out, err

            if self.backend == "openssh":
                cmd = self._base_ssh_args() + [self._ssh_target(), remote_cmd]
                creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
                proc = subprocess.run(
                    cmd,
                    input=stdin_bytes,
                    capture_output=True,
                    timeout=timeout,
                    creationflags=creationflags,
                )
                return proc.returncode, proc.stdout, proc.stderr.decode("utf-8", errors="replace")

            raise RuntimeError("SSH session is not connected.")

    def fetch_remote_file(self, remote_path: str, timeout: int = 20) -> str:
        """Read a text file (such as kubeconfig) from the jump host, supporting `~`."""
        expanded = shlex.quote(remote_path)
        if remote_path.startswith("~/"):
            rest = shlex.quote(remote_path[2:])
            cmd = f'cat "$HOME/"{rest}'
        elif remote_path == "~":
            raise ValueError("Remote kubeconfig path must point to a file, not '~'.")
        else:
            cmd = f"cat {expanded}"
        code, out, err = self.run_command(cmd, timeout=timeout)
        if code != 0:
            raise RuntimeError(
                f"Failed to read remote kubeconfig '{remote_path}': {err.strip() or out.strip()}"
            )
        return out

    def discover_kubeconfigs(self) -> List[str]:
        """Search common kubeconfig locations on the jump host."""
        cmd = (
            'for f in "$HOME/.kube/config" "$HOME/.kube/"*.yaml "$HOME/.kube/"*.yml '
            '/etc/kubernetes/admin.conf /etc/rancher/k3s/k3s.yaml; do '
            '[ -f "$f" ] && [ -r "$f" ] && echo "$f"; '
            'done; true'
        )
        code, out, _ = self.run_command(cmd, timeout=15)
        if code != 0:
            return []
        paths: List[str] = []
        seen = set()
        for line in out.splitlines():
            p = line.strip()
            if p and p not in seen:
                seen.add(p)
                paths.append(p)
        return paths

    def start_tunnel(self, remote_host: str, remote_port: int) -> int:
        """Open a local TCP port forward 127.0.0.1:<local_port> -> remote_host:remote_port."""
        self.stop_tunnel()
        if not remote_host:
            raise ValueError("Cluster API server host is empty.")
        local_port = find_free_local_port()

        if self.backend.startswith("paramiko"):
            if self._client is None:
                raise RuntimeError("SSH session is not connected.")
            transport = self._client.get_transport()
            if transport is None or not transport.is_active():
                raise RuntimeError("SSH transport is not active.")
            server = _ForwardServer(
                ("127.0.0.1", local_port),
                _ForwardHandler,
                transport,
                remote_host,
                int(remote_port),
            )
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            self._forward_server = server
            self._forward_thread = thread
            self.local_port = local_port
            return local_port

        if self.backend == "openssh":
            cmd = self._base_ssh_args() + [
                "-N",
                "-o",
                "ExitOnForwardFailure=yes",
                "-L",
                f"127.0.0.1:{local_port}:{remote_host}:{int(remote_port)}",
                self._ssh_target(),
            ]
            creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=creationflags,
            )
            # Wait briefly for the local listening port to come up or process to exit.
            deadline = time.time() + 10.0
            ready = False
            while time.time() < deadline:
                if proc.poll() is not None:
                    err = (proc.stderr.read() if proc.stderr else "").strip()
                    raise RuntimeError(f"SSH tunnel exited immediately: {err or 'unknown error'}")
                try:
                    with socket.create_connection(("127.0.0.1", local_port), timeout=0.3):
                        ready = True
                        break
                except OSError:
                    time.sleep(0.15)
            if not ready:
                proc.terminate()
                raise RuntimeError(
                    f"Timed out waiting for SSH tunnel on 127.0.0.1:{local_port} "
                    f"-> {remote_host}:{remote_port}"
                )
            self._openssh_tunnel_proc = proc
            self.local_port = local_port
            return local_port

        raise RuntimeError("SSH session is not connected.")

    def stop_tunnel(self) -> None:
        if self._forward_server is not None:
            try:
                self._forward_server.shutdown()
                self._forward_server.server_close()
            except Exception:
                pass
            self._forward_server = None
            self._forward_thread = None
        if self._openssh_tunnel_proc is not None:
            try:
                self._openssh_tunnel_proc.terminate()
                self._openssh_tunnel_proc.wait(timeout=3)
            except Exception:
                try:
                    self._openssh_tunnel_proc.kill()
                except Exception:
                    pass
            self._openssh_tunnel_proc = None
        self.local_port = None

    def close(self) -> None:
        self.stop_tunnel()
        if self._client is not None:
            try:
                self._client.close()
            except Exception:
                pass
            self._client = None
        if self._jump_client is not None:
            try:
                self._jump_client.close()
            except Exception:
                pass
            self._jump_client = None
        self.backend = ""
