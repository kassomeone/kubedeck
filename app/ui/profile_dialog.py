"""Modern Jump Host Connection Manager dialog."""

from __future__ import annotations

from typing import List, Optional

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.config_store import ConnectionProfile, ProfileStore
from app.secrets_store import SecretsStore, is_supported as dpapi_supported
from app.ssh_tunnel import HAS_PARAMIKO, JumpHostSession
from app.ui import icons


class ProfileManagerDialog(QDialog):
    """Manage saved jump-host profiles, auto-detect remote kubeconfigs, and connect."""

    def __init__(self, store: ProfileStore, parent=None, selected_id: str = "") -> None:
        super().__init__(parent)
        self.store = store
        self.secrets = SecretsStore()
        self.profiles: List[ConnectionProfile] = self.store.load()
        self.chosen_profile: Optional[ConnectionProfile] = None
        self.chosen_password: Optional[str] = None
        self.chosen_passphrase: Optional[str] = None
        self.chosen_jump_password: Optional[str] = None
        self._current_profile: Optional[ConnectionProfile] = None

        self.setWindowTitle("Connections — KubeDeck")
        self.resize(980, 680)
        self._build_ui()
        self._reload_list(select_id=selected_id)

    def _section_title(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setObjectName("SectionHeading")
        return lbl

    def _field_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setObjectName("FieldLabel")
        return lbl

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Left Sidebar: Saved Profiles ──
        left_panel = QFrame()
        left_panel.setObjectName("SidebarPanel")
        left_panel.setFixedWidth(255)
        left = QVBoxLayout(left_panel)
        left.setContentsMargins(16, 18, 16, 16)
        left.setSpacing(12)

        brand_row = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(icons.render_pixmap("bastion", "#DB0011", 18))
        brand_row.addWidget(logo)
        title = QLabel("Connections")
        title.setObjectName("DialogTitle")
        brand_row.addWidget(title)
        brand_row.addStretch()
        left.addLayout(brand_row)

        sub = QLabel("Saved cluster connections")
        sub.setObjectName("Muted")
        left.addWidget(sub)

        self.profile_list = QListWidget()
        self.profile_list.setObjectName("ProfileList")
        self.profile_list.currentItemChanged.connect(self._on_list_changed)
        left.addWidget(self.profile_list, 1)

        list_btns = QHBoxLayout()
        list_btns.setSpacing(8)
        add_btn = QPushButton(" New")
        add_btn.setIcon(icons.icon("plus", "#C9D1D9", 14))
        add_btn.setIconSize(QSize(14, 14))
        add_btn.clicked.connect(self._new_profile)
        del_btn = QPushButton(" Delete")
        del_btn.setObjectName("DangerButton")
        del_btn.setIcon(icons.icon("trash", "#F87171", 14))
        del_btn.setIconSize(QSize(14, 14))
        del_btn.clicked.connect(self._delete_profile)
        list_btns.addWidget(add_btn, 1)
        list_btns.addWidget(del_btn)
        left.addLayout(list_btns)

        root.addWidget(left_panel)

        # ── Right Pane: Form + Footer ──
        right_wrap = QWidget()
        right_outer = QVBoxLayout(right_wrap)
        right_outer.setContentsMargins(0, 0, 0, 0)
        right_outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setObjectName("DialogScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        form_host = QWidget()
        form_host.setObjectName("DialogFormHost")
        f = QVBoxLayout(form_host)
        f.setContentsMargins(28, 22, 28, 18)
        f.setSpacing(10)

        # Profile Name
        f.addWidget(self._field_label("Connection Name"))
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("e.g. Prod Cluster")
        f.addWidget(self.name_edit)

        # Visual Mode Selector Cards
        f.addWidget(self._section_title("Connection Method"))
        mode_row = QHBoxLayout()
        mode_row.setSpacing(10)
        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        self.mode_buttons = {}

        mode_specs = [
            ("local", "Local Kubeconfig", "Direct connection\nNo SSH required"),
            ("remote_ssh", "SSH Remote kubectl", "Via SSH bastion host\nBest for org VPN/DNS"),
            ("ssh_tunnel", "SSH Tunnel", "Port-forward API locally\nRewrites kubeconfig"),
        ]
        for key, heading, desc in mode_specs:
            btn = QPushButton(f"{heading}\n{desc}")
            btn.setObjectName("ModeCard")
            btn.setCheckable(True)
            btn.setMinimumHeight(68)
            btn.setMinimumWidth(0)
            btn.clicked.connect(lambda _c, k=key: self._set_mode(k))
            self.mode_group.addButton(btn)
            self.mode_buttons[key] = btn
            mode_row.addWidget(btn, 1)
        f.addLayout(mode_row)

        self._selected_mode = "remote_ssh"
        if not HAS_PARAMIKO:
            backend_lbl = QLabel("Tip: Using system OpenSSH (key/agent auth).")
            backend_lbl.setObjectName("Muted")
            f.addWidget(backend_lbl)

        # Jump Host SSH Section
        self.ssh_section = QWidget()
        ssh_layout = QGridLayout(self.ssh_section)
        ssh_layout.setContentsMargins(0, 6, 0, 0)
        ssh_layout.setHorizontalSpacing(12)
        ssh_layout.setVerticalSpacing(8)

        ssh_header = self._section_title("Target Server (where kubectl / kubeconfig lives)")
        ssh_layout.addWidget(ssh_header, 0, 0, 1, 3)

        ssh_layout.addWidget(self._field_label("Server Host"), 1, 0, 1, 2)
        ssh_layout.addWidget(self._field_label("Port"), 1, 2)

        self.ssh_host_edit = QLineEdit()
        self.ssh_host_edit.setPlaceholderText("k8s-cli-server.company.internal")
        ssh_layout.addWidget(self.ssh_host_edit, 2, 0, 1, 2)

        self.ssh_port_spin = QSpinBox()
        self.ssh_port_spin.setRange(1, 65535)
        self.ssh_port_spin.setValue(22)
        ssh_layout.addWidget(self.ssh_port_spin, 2, 2)

        ssh_layout.addWidget(self._field_label("Server Username"), 3, 0)
        ssh_layout.addWidget(self._field_label("Server Password (session only)"), 3, 1, 1, 2)

        self.ssh_user_edit = QLineEdit()
        self.ssh_user_edit.setPlaceholderText("your-username")
        ssh_layout.addWidget(self.ssh_user_edit, 4, 0)

        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText("Never saved to disk")
        ssh_layout.addWidget(self.password_edit, 4, 1, 1, 2)

        ssh_layout.addWidget(self._field_label("Jump Host (optional, to reach server above)"), 5, 0)
        ssh_layout.addWidget(self._field_label("Jump Password (optional, session only)"), 5, 1, 1, 2)

        self.proxy_jump_edit = QLineEdit()
        self.proxy_jump_edit.setPlaceholderText("user@jumphost:22 (leave blank if direct)")
        ssh_layout.addWidget(self.proxy_jump_edit, 6, 0)

        self.jump_password_edit = QLineEdit()
        self.jump_password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.jump_password_edit.setPlaceholderText("Blank = reuse server password")
        ssh_layout.addWidget(self.jump_password_edit, 6, 1, 1, 2)

        ssh_layout.addWidget(self._field_label("Private Key Path (optional)"), 7, 0, 1, 2)
        ssh_layout.addWidget(self._field_label("Key Passphrase"), 7, 2)

        key_row = QHBoxLayout()
        self.ssh_key_edit = QLineEdit()
        self.ssh_key_edit.setPlaceholderText("~/.ssh/id_ed25519")
        browse_key_btn = QPushButton("Browse...")
        browse_key_btn.clicked.connect(self._browse_ssh_key)
        key_row.addWidget(self.ssh_key_edit, 1)
        key_row.addWidget(browse_key_btn)
        ssh_layout.addLayout(key_row, 8, 0, 1, 2)

        self.passphrase_edit = QLineEdit()
        self.passphrase_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.passphrase_edit.setPlaceholderText("Optional")
        ssh_layout.addWidget(self.passphrase_edit, 8, 2)

        ssh_layout.addWidget(self._field_label("Jump Key Path (optional)"), 9, 0, 1, 2)
        jkey_row = QHBoxLayout()
        self.jump_key_edit = QLineEdit()
        self.jump_key_edit.setPlaceholderText("Blank = reuse server key path")
        browse_jkey_btn = QPushButton("Browse...")
        browse_jkey_btn.clicked.connect(self._browse_jump_key)
        jkey_row.addWidget(self.jump_key_edit, 1)
        jkey_row.addWidget(browse_jkey_btn)
        ssh_layout.addLayout(jkey_row, 10, 0, 1, 2)

        flags_row = QHBoxLayout()
        self.agent_check = QCheckBox("Use SSH Agent / default keys")
        self.agent_check.setChecked(True)
        self.strict_check = QCheckBox("Strict host key checking")
        flags_row.addWidget(self.agent_check)
        flags_row.addWidget(self.strict_check)
        flags_row.addStretch()
        ssh_layout.addLayout(flags_row, 11, 0, 1, 3)

        self.remember_pw_check = QCheckBox(
            "Remember passwords on this Windows account (encrypted via DPAPI)"
        )
        self.remember_pw_check.setVisible(dpapi_supported())
        self.remember_pw_check.setToolTip(
            "Encrypts passwords using Windows CryptProtectData tied to your login. Never stored as plaintext."
        )
        ssh_layout.addWidget(self.remember_pw_check, 12, 0, 1, 3)
        f.addWidget(self.ssh_section)

        # Kubeconfig Section
        f.addWidget(self._section_title("Kubeconfig"))
        self.remote_kc_label = self._field_label("Remote Kubeconfig Path (on SSH Host)")
        f.addWidget(self.remote_kc_label)
        remote_row = QHBoxLayout()
        self.remote_kc_edit = QLineEdit()
        self.remote_kc_edit.setPlaceholderText("~/.kube/config")
        self.detect_btn = QPushButton("Auto-Detect")
        self.detect_btn.clicked.connect(self._auto_detect_kubeconfig)
        remote_row.addWidget(self.remote_kc_edit, 1)
        remote_row.addWidget(self.detect_btn)
        f.addLayout(remote_row)

        self.local_kc_label = self._field_label("Local Kubeconfig Path")
        f.addWidget(self.local_kc_label)
        local_row = QHBoxLayout()
        self.local_kc_edit = QLineEdit()
        self.local_kc_edit.setPlaceholderText("~/.kube/config")
        self.browse_kc_btn = QPushButton("Browse...")
        self.browse_kc_btn.clicked.connect(self._browse_local_kc)
        local_row.addWidget(self.local_kc_edit, 1)
        local_row.addWidget(self.browse_kc_btn)
        f.addLayout(local_row)

        extras = QHBoxLayout()
        extras.setSpacing(12)
        kc_bin_col = QVBoxLayout()
        kc_bin_col.addWidget(self._field_label("kubectl Binary"))
        self.kubectl_edit = QLineEdit()
        self.kubectl_edit.setPlaceholderText("kubectl")
        kc_bin_col.addWidget(self.kubectl_edit)
        extras.addLayout(kc_bin_col, 1)

        ns_col = QVBoxLayout()
        ns_col.addWidget(self._field_label("Default Namespace"))
        self.default_ns_edit = QLineEdit()
        self.default_ns_edit.setPlaceholderText("e.g. payments-dev")
        ns_col.addWidget(self.default_ns_edit)
        extras.addLayout(ns_col, 1)
        f.addLayout(extras)

        f.addWidget(self._field_label("Known Namespaces (optional — for dev RBAC)"))
        self.known_ns_edit = QLineEdit()
        self.known_ns_edit.setPlaceholderText("payments-dev, orders-dev, shared-tools (comma-separated)")
        f.addWidget(self.known_ns_edit)

        self.insecure_tls_check = QCheckBox(
            "Skip TLS verify in SSH tunnel mode (if server cert lacks matching SAN)"
        )
        f.addWidget(self.insecure_tls_check)
        f.addStretch()

        scroll.setWidget(form_host)
        right_outer.addWidget(scroll, 1)

        # Sticky Footer
        footer = QFrame()
        footer.setObjectName("SidebarFooter")
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(24, 12, 24, 12)
        fl.setSpacing(10)

        self.save_btn = QPushButton("Save Profile")
        self.save_btn.clicked.connect(self._save_current)
        fl.addWidget(self.save_btn)
        fl.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        fl.addWidget(cancel_btn)

        self.connect_btn = QPushButton("Save && Connect")
        self.connect_btn.setObjectName("PrimaryButton")
        self.connect_btn.clicked.connect(self._save_and_connect)
        fl.addWidget(self.connect_btn)
        right_outer.addWidget(footer)

        root.addWidget(right_wrap, 1)

    def _set_mode(self, mode: str) -> None:
        self._selected_mode = mode
        if mode in self.mode_buttons:
            self.mode_buttons[mode].setChecked(True)
        is_ssh = mode in ("remote_ssh", "ssh_tunnel")
        self.ssh_section.setVisible(is_ssh)
        self.remote_kc_label.setVisible(is_ssh)
        self.remote_kc_edit.setVisible(is_ssh)
        self.detect_btn.setVisible(is_ssh)
        self.local_kc_label.setVisible(mode == "local")
        self.local_kc_edit.setVisible(mode == "local")
        self.browse_kc_btn.setVisible(mode == "local")
        self.insecure_tls_check.setVisible(mode == "ssh_tunnel")

    def _reload_list(self, select_id: str = "") -> None:
        self.profile_list.clear()
        if not self.profiles:
            self._new_profile()
            return
        selected_row = 0
        for idx, p in enumerate(self.profiles):
            item = QListWidgetItem(f"{p.name}\n{p.display_target()}")
            item.setIcon(icons.icon("bastion", "#FF5C6C", 16))
            item.setData(Qt.ItemDataRole.UserRole, p.id)
            self.profile_list.addItem(item)
            if p.id == select_id:
                selected_row = idx
        self.profile_list.setCurrentRow(selected_row)

    def _on_list_changed(self, current: Optional[QListWidgetItem], _prev) -> None:
        if not current:
            return
        pid = current.data(Qt.ItemDataRole.UserRole)
        for p in self.profiles:
            if p.id == pid:
                self._populate_form(p)
                return

    def _populate_form(self, p: ConnectionProfile) -> None:
        self._current_profile = p
        self.name_edit.setText(p.name)
        self._set_mode(p.mode if p.mode in self.mode_buttons else "remote_ssh")
        self.ssh_host_edit.setText(p.ssh_host)
        self.ssh_port_spin.setValue(int(p.ssh_port or 22))
        self.ssh_user_edit.setText(p.ssh_user)
        self.ssh_key_edit.setText(p.ssh_key_path)
        self.jump_key_edit.setText(p.proxy_jump_key_path)
        self.proxy_jump_edit.setText(p.proxy_jump)
        self.agent_check.setChecked(p.use_ssh_agent)
        self.strict_check.setChecked(p.strict_host_key)
        self.remote_kc_edit.setText(p.remote_kubeconfig or "~/.kube/config")
        self.local_kc_edit.setText(p.local_kubeconfig or "~/.kube/config")
        self.kubectl_edit.setText(p.kubectl_path or "kubectl")
        self.default_ns_edit.setText(p.default_namespace or "default")
        self.known_ns_edit.setText(p.known_namespaces or "")
        self.insecure_tls_check.setChecked(p.insecure_skip_tls_verify)
        has_saved = dpapi_supported() and self.secrets.has_any(p.id)
        self.remember_pw_check.setChecked(has_saved)
        if has_saved:
            self.password_edit.setText(self.secrets.get(p.id, "server") or "")
            self.jump_password_edit.setText(self.secrets.get(p.id, "jump") or "")
            self.passphrase_edit.setText(self.secrets.get(p.id, "passphrase") or "")
        else:
            self.password_edit.clear()
            self.jump_password_edit.clear()
            self.passphrase_edit.clear()

    def _collect_profile(self) -> ConnectionProfile:
        base_id = self._current_profile.id if self._current_profile else None
        p = ConnectionProfile(
            name=self.name_edit.text().strip() or "New Connection",
            mode=self._selected_mode,
            ssh_host=self.ssh_host_edit.text().strip(),
            ssh_port=self.ssh_port_spin.value(),
            ssh_user=self.ssh_user_edit.text().strip(),
            ssh_key_path=self.ssh_key_edit.text().strip(),
            use_ssh_agent=self.agent_check.isChecked(),
            proxy_jump=self.proxy_jump_edit.text().strip(),
            proxy_jump_key_path=self.jump_key_edit.text().strip(),
            remote_kubeconfig=self.remote_kc_edit.text().strip() or "~/.kube/config",
            local_kubeconfig=self.local_kc_edit.text().strip() or "~/.kube/config",
            default_namespace=self.default_ns_edit.text().strip() or "default",
            known_namespaces=self.known_ns_edit.text().strip(),
            kubectl_path=self.kubectl_edit.text().strip() or "kubectl",
            strict_host_key=self.strict_check.isChecked(),
            insecure_skip_tls_verify=self.insecure_tls_check.isChecked(),
        )
        if base_id:
            p.id = base_id
        return p

    def _new_profile(self) -> None:
        p = ConnectionProfile(name=f"Cluster {len(self.profiles) + 1}")
        self.profiles.append(p)
        self._reload_list(select_id=p.id)

    def _delete_profile(self) -> None:
        if not self._current_profile:
            return
        pid = self._current_profile.id
        self.profiles = self.store.delete(pid)
        self.secrets.delete_profile(pid)
        self._current_profile = None
        self._reload_list()

    def _save_current(self) -> Optional[ConnectionProfile]:
        # Capture secrets BEFORE _reload_list() triggers _populate_form().
        remember = dpapi_supported() and self.remember_pw_check.isChecked()
        password = self.password_edit.text() or None
        jump_password = self.jump_password_edit.text() or None
        passphrase = self.passphrase_edit.text() or None

        p = self._collect_profile()
        if p.mode in ("remote_ssh", "ssh_tunnel") and not p.ssh_host:
            QMessageBox.warning(self, "Missing Jump Host", "Please enter the jump host SSH address.")
            return None
        self.profiles = self.store.upsert(p)
        if remember:
            self.secrets.set_profile_secrets(
                p.id,
                password=password,
                jump_password=jump_password,
                passphrase=passphrase,
            )
        else:
            self.secrets.delete_profile(p.id)
        self._reload_list(select_id=p.id)
        return p

    def _save_and_connect(self) -> None:
        # Capture session secrets BEFORE _save_current() reloads the list and clears fields!
        password = self.password_edit.text() or None
        jump_password = self.jump_password_edit.text() or None
        passphrase = self.passphrase_edit.text() or None
        p = self._save_current()
        if not p:
            return
        self.chosen_profile = p
        self.chosen_password = password
        self.chosen_jump_password = jump_password
        self.chosen_passphrase = passphrase
        self.accept()

    def _browse_ssh_key(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select SSH Private Key")
        if path:
            self.ssh_key_edit.setText(path)

    def _browse_jump_key(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select Jump Host Private Key")
        if path:
            self.jump_key_edit.setText(path)

    def _browse_local_kc(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select Local Kubeconfig")
        if path:
            self.local_kc_edit.setText(path)

    def _auto_detect_kubeconfig(self) -> None:
        p = self._collect_profile()
        if not p.ssh_host:
            QMessageBox.warning(self, "Missing Jump Host", "Enter the jump host SSH address first.")
            return
        session = JumpHostSession(
            p,
            password=self.password_edit.text() or None,
            key_passphrase=self.passphrase_edit.text() or None,
            jump_password=self.jump_password_edit.text() or None,
        )
        try:
            session.connect()
            found = session.discover_kubeconfigs()
        except Exception as exc:
            QMessageBox.critical(self, "SSH Error", f"Could not connect to jump host:\n{exc}")
            return
        finally:
            session.close()

        if not found:
            QMessageBox.information(
                self,
                "No Kubeconfig Found",
                "Connected to the jump host, but no readable kubeconfig was found in standard paths.\n"
                "Please enter the remote path manually (e.g. ~/.kube/config).",
            )
            return
        self.remote_kc_edit.setText(found[0])
        QMessageBox.information(
            self,
            "Kubeconfig Detected",
            "Found kubeconfig file(s) on jump host:\n\n" + "\n".join(found) + f"\n\nSelected: {found[0]}",
        )
