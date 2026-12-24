"""Unit tests for KubeBastion core modules."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.config_store import ConnectionProfile, ProfileStore
from app.k8s_client import K8sClient, _extract_row
from app.kubeconfig import (
    list_contexts,
    parse_kubeconfig,
    parse_server_url,
    rewrite_kubeconfig_for_tunnel,
)

SAMPLE_KUBECONFIG = """
apiVersion: v1
kind: Config
current-context: prod-ctx
clusters:
- name: prod-cluster
  cluster:
    server: https://k8s-api.internal.corp:6443
    certificate-authority-data: Q0FDQVRB
- name: staging-cluster
  cluster:
    server: https://staging-api.internal.corp
contexts:
- name: prod-ctx
  context:
    cluster: prod-cluster
    user: prod-user
    namespace: payments
- name: staging-ctx
  context:
    cluster: staging-cluster
    user: staging-user
users:
- name: prod-user
  user:
    token: fake
"""


class TestKubeconfig(unittest.TestCase):
    def test_parse_and_list_contexts(self):
        cfg = parse_kubeconfig(SAMPLE_KUBECONFIG)
        current, eps = list_contexts(cfg)
        self.assertEqual(current, "prod-ctx")
        self.assertEqual(len(eps), 2)
        self.assertEqual(eps[0].host, "k8s-api.internal.corp")
        self.assertEqual(eps[0].port, 6443)
        self.assertEqual(eps[0].namespace, "payments")
        self.assertEqual(eps[1].port, 443)

    def test_parse_server_url(self):
        self.assertEqual(parse_server_url("https://10.0.0.5:8443"), ("10.0.0.5", 8443, "https"))
        self.assertEqual(parse_server_url("http://localhost"), ("localhost", 80, "http"))

    def test_rewrite_preserves_tls_sni(self):
        cfg = parse_kubeconfig(SAMPLE_KUBECONFIG)
        rewritten = rewrite_kubeconfig_for_tunnel(cfg, "prod-ctx", 54321, insecure_skip_tls_verify=False)
        cluster = rewritten["clusters"][0]["cluster"]
        self.assertEqual(cluster["server"], "https://127.0.0.1:54321")
        self.assertEqual(cluster["tls-server-name"], "k8s-api.internal.corp")
        self.assertEqual(cluster["certificate-authority-data"], "Q0FDQVRB")
        # Original dict must not be mutated
        self.assertEqual(cfg["clusters"][0]["cluster"]["server"], "https://k8s-api.internal.corp:6443")

    def test_rewrite_insecure_skip_tls(self):
        cfg = parse_kubeconfig(SAMPLE_KUBECONFIG)
        rewritten = rewrite_kubeconfig_for_tunnel(cfg, "prod-ctx", 54322, insecure_skip_tls_verify=True)
        cluster = rewritten["clusters"][0]["cluster"]
        self.assertTrue(cluster["insecure-skip-tls-verify"])
        self.assertNotIn("certificate-authority-data", cluster)
        self.assertNotIn("tls-server-name", cluster)


class TestProfileStore(unittest.TestCase):
    def test_crud(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ProfileStore(Path(tmp) / "profiles.json")
            self.assertEqual(store.load(), [])
            p = ConnectionProfile(name="Corp Bastion", ssh_host="bastion.corp", ssh_user="alice")
            store.upsert(p)
            loaded = store.load()
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0].name, "Corp Bastion")
            self.assertEqual(loaded[0].display_target(), "alice@bastion.corp")
            store.delete(p.id)
            self.assertEqual(store.load(), [])

    def test_parsed_known_namespaces(self):
        p = ConnectionProfile(
            name="Dev Bastion",
            known_namespaces="payments-dev, orders-dev; payments-dev\nshared-tools , ",
        )
        self.assertEqual(
            p.parsed_known_namespaces(),
            ["payments-dev", "orders-dev", "shared-tools"],
        )

    def test_verify_namespace_access(self):
        client = K8sClient()
        # Rejects invalid DNS-1123 names before running kubectl
        ok, reason = client.verify_namespace_access("Bad_NS!")
        self.assertFalse(ok)
        self.assertIn("not a valid", reason)

        # Succeeds when kubectl returns 0
        client.run_kubectl = lambda args, timeout=15: (0, "pod/web-1\n", "")
        ok, reason = client.verify_namespace_access("payments-dev")
        self.assertTrue(ok)
        self.assertEqual(reason, "")

        # Fails when RBAC denies access
        client.run_kubectl = lambda args, timeout=15: (1, "", "Error from server (Forbidden): pods is forbidden")
        ok, reason = client.verify_namespace_access("secret-ns")
        self.assertFalse(ok)
        self.assertIn("Forbidden", reason)

    def test_exec_console_tracks_cwd_and_exit_code(self):
        client = K8sClient()
        client.run_kubectl = lambda args, timeout=45: (
            0,
            "app.py\nconfig.yaml\n__KB_CWD_MARKER_9X4F__:/app:0\n",
            "",
        )
        out, new_cwd, rc = client.exec_console_command("web-1", "dev", "cd /app && ls", cwd="/")
        self.assertEqual(out, "app.py\nconfig.yaml")
        self.assertEqual(new_cwd, "/app")
        self.assertEqual(rc, 0)

    def test_upload_and_download_binary_stream(self):
        client = K8sClient()
        captured = {}

        def fake_bytes(args, timeout=180, stdin_bytes=None):
            captured["args"] = args
            captured["stdin"] = stdin_bytes
            return 0, b"\x00\x01binary-ok", ""

        client.run_kubectl_bytes = fake_bytes
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "up.bin"
            src.write_bytes(b"hello\x00world")
            n = client.upload_file_to_pod("web-1", "dev", str(src), "/app/up.bin", container="api")
            self.assertEqual(n, 11)
            self.assertEqual(captured["stdin"], b"hello\x00world")
            self.assertIn("-i", captured["args"])
            self.assertIn("-c", captured["args"])

            dst = Path(tmp) / "down.bin"
            m = client.download_file_from_pod("web-1", "dev", "/app/down.bin", str(dst))
            self.assertEqual(m, len(b"\x00\x01binary-ok"))
            self.assertEqual(dst.read_bytes(), b"\x00\x01binary-ok")

    def test_parse_jump_spec(self):
        from app.ssh_tunnel import parse_jump_spec

        self.assertEqual(parse_jump_spec("alice@jump.corp:2222"), ("alice", "jump.corp", 2222))
        self.assertEqual(parse_jump_spec("bob@jump.corp"), ("bob", "jump.corp", 22))
        self.assertEqual(parse_jump_spec("jump.corp", default_user="dev"), ("dev", "jump.corp", 22))
        self.assertEqual(parse_jump_spec("jump.corp:2022", default_user="dev"), ("dev", "jump.corp", 2022))

    def test_secrets_store_dpapi_roundtrip(self):
        from app.secrets_store import SecretsStore, is_supported

        if not is_supported():
            self.skipTest("DPAPI only available on Windows")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "secrets.json"
            store = SecretsStore(path)
            store.set_profile_secrets("p1", password="s3cr3t-value", jump_password="jump-value")
            # Ensure plaintext is NOT written to disk
            raw_disk = path.read_text(encoding="utf-8")
            self.assertNotIn("s3cr3t-value", raw_disk)
            self.assertNotIn("jump-value", raw_disk)
            self.assertTrue(store.has_any("p1"))
            self.assertEqual(store.get("p1", "server"), "s3cr3t-value")
            self.assertEqual(store.get("p1", "jump"), "jump-value")
            self.assertIsNone(store.get("p1", "passphrase"))
            store.delete_profile("p1")
            self.assertFalse(store.has_any("p1"))


class TestK8sClientHelpers(unittest.TestCase):
    def test_remote_kubectl_cmd_quotes_tilde_safely(self):
        client = K8sClient()
        client.profile = ConnectionProfile(
            name="test",
            mode="remote_ssh",
            remote_kubeconfig="~/.kube/config",
            kubectl_path="kubectl",
        )
        client.current_context = "prod-ctx"
        cmd = client._build_remote_kubectl_cmd(["get", "pods", "-n", "default"])
        self.assertIn('"$HOME/".kube/config', cmd)
        self.assertIn("--context prod-ctx", cmd)
        self.assertIn("get pods -n default", cmd)

    def test_extract_pod_row(self):
        item = {
            "metadata": {"name": "web-123", "namespace": "app", "creationTimestamp": "2026-01-01T00:00:00Z"},
            "spec": {"nodeName": "node-1", "containers": [{"name": "c1"}]},
            "status": {
                "phase": "Running",
                "podIP": "10.244.0.9",
                "containerStatuses": [{"ready": True, "restartCount": 2}],
            },
        }
        name, ns, cols = _extract_row("pods", item)
        self.assertEqual(name, "web-123")
        self.assertEqual(ns, "app")
        self.assertEqual(cols[1], "Running")
        self.assertEqual(cols[2], "1/1")
        self.assertEqual(cols[3], "2")


if __name__ == "__main__":
    unittest.main()
