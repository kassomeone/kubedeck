"""Main modern desktop window for KubeBastion."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Dict, List, Optional

from PySide6.QtCore import QEvent, QSize, Qt, QThreadPool, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from app.config_store import ConnectionProfile, ProfileStore
from app.k8s_client import RESOURCE_SPEC_BY_KEY, K8sClient
from app.kubeconfig import ClusterEndpoint
from app.secrets_store import SecretsStore
from app.theme import build_qss
from app.ui import icons
from app.ui.detail_drawer import DetailDrawer
from app.ui.profile_dialog import ProfileManagerDialog
from app.ui.resource_sidebar import ResourceSidebar
from app.ui.resource_table import ResourceTable
from app.ui.update_dialog import UpdateDialog
from app.updater import UpdatePlan, check_for_updates, get_installed_version
from app.workers import FunctionWorker

NAV_GROUPS = [
    ("WORKLOADS", ["pods", "deployments", "statefulsets", "daemonsets"]),
    ("NETWORK", ["services", "ingresses"]),
    ("CONFIG", ["configmaps", "secrets"]),
    ("CLUSTER", ["events", "nodes", "namespaces"]),
]


UI_PREFS_PATH = Path.home() / ".config" / "kubebastion" / "ui_prefs.json"
IDLE_DISCONNECT_MINUTES = 15
IDLE_DISCONNECT_SECONDS = IDLE_DISCONNECT_MINUTES * 60


def _load_ui_prefs() -> dict:
    try:
        if UI_PREFS_PATH.exists():
            data = json.loads(UI_PREFS_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def _save_ui_prefs(updates: dict) -> None:
    try:
        prefs = _load_ui_prefs()
        prefs.update(updates)
        UI_PREFS_PATH.parent.mkdir(parents=True, exist_ok=True)
        UI_PREFS_PATH.write_text(json.dumps(prefs, indent=2), encoding="utf-8")
    except OSError:
        pass


def load_ui_theme() -> str:
    theme = _load_ui_prefs().get("theme")
    return str(theme) if theme in ("dark", "light") else "light"


def save_ui_theme(theme: str) -> None:
    _save_ui_prefs({"theme": theme})


def load_last_namespace(profile_id: str = "") -> str:
    prefs = _load_ui_prefs()
    if profile_id:
        per_profile = prefs.get("last_namespaces")
        if isinstance(per_profile, dict) and per_profile.get(profile_id):
            return str(per_profile[profile_id])
    return str(prefs.get("last_namespace") or "")


def save_last_namespace(namespace: str, profile_id: str = "") -> None:
    if not namespace:
        return
    prefs = _load_ui_prefs()
    updates: dict = {"last_namespace": namespace}
    if profile_id:
        per_profile = prefs.get("last_namespaces")
        if not isinstance(per_profile, dict):
            per_profile = {}
        per_profile[profile_id] = namespace
        updates["last_namespaces"] = per_profile
    _save_ui_prefs(updates)


def _apply_theme_qss(app, theme: str) -> None:
    asset_dir = Path.home() / ".config" / "kubebastion" / "assets"
    chevron_color = "#6B7280" if theme == "light" else "#8B949E"
    close_color = "#6B7280" if theme == "light" else "#8B949E"
    chevron_path = icons.save_svg_file("chevron_down", chevron_color, str(asset_dir / f"chevron_down_{theme}.svg"))
    check_path = icons.save_svg_file("check", "#FFFFFF", str(asset_dir / "check.svg"))
    close_path = icons.save_svg_file("close", close_color, str(asset_dir / f"close_{theme}.svg"))
    close_hover_path = icons.save_svg_file("close", "#0891B2", str(asset_dir / "close_hover.svg"))
    app.setStyleSheet(
        build_qss(
            chevron_svg=chevron_path,
            check_svg=check_path,
            close_svg=close_path,
            close_hover_svg=close_hover_path,
            theme=theme,
        )
    )


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self._theme = load_ui_theme()
        self.setWindowTitle("Podline")
        self.setWindowIcon(icons.build_app_icon())
        self.resize(1380, 860)

        self.store = ProfileStore()
        self.secrets = SecretsStore()
        self.client = K8sClient()
        self.pool = QThreadPool.globalInstance()
        self._active_workers = set()

        self._current_spec_key = "pods"
        self._current_namespace = load_last_namespace() or "default"
        self._selected_name = ""
        self._selected_ns = ""
        self._list_req_id = 0
        self._sidebar_req_id = 0
        # Remember open sidebar item per resource menu: spec_key -> (name, namespace)
        self._sidebar_state_by_type: Dict[str, tuple[str, str]] = {}
        # Stale-while-revalidate cache for instant menu switching: (namespace, spec_key) -> rows
        self._list_cache: Dict[tuple[str, str], list] = {}
        self._active_profile: Optional[ConnectionProfile] = None
        self._pending_update: Optional[UpdatePlan] = None
        self._nav_buttons: Dict[str, QPushButton] = {}

        root = QWidget()
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        root_layout.addWidget(self._build_topbar())

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self._build_sidebar())

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_welcome_page())
        self.stack.addWidget(self._build_workspace_page())
        body.addWidget(self.stack, 1)

        root_layout.addLayout(body, 1)
        self.setCentralWidget(root)

        self._build_statusbar()

        self._auto_timer = QTimer(self)
        self._auto_timer.setInterval(15000)
        self._auto_timer.timeout.connect(self._refresh_resources)

        # Auto-disconnect after prolonged user inactivity
        self._last_activity = time.monotonic()
        self._idle_timer = QTimer(self)
        self._idle_timer.setInterval(30000)
        self._idle_timer.timeout.connect(self._check_idle_disconnect)
        self._idle_timer.start()
        app_inst = QApplication.instance()
        if app_inst is not None:
            app_inst.installEventFilter(self)

        self._set_connected_ui(False)
        self._rebuild_quick_profiles()
        self._setup_shortcuts()
        # Silent background delta-update check shortly after startup
        QTimer.singleShot(3000, self._check_updates_silently)

    def _setup_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+K"), self, activated=lambda: self.filter_edit.setFocus())
        QShortcut(QKeySequence("Ctrl+R"), self, activated=self._refresh_resources)
        QShortcut(QKeySequence("F5"), self, activated=self._refresh_resources)
        QShortcut(QKeySequence("Ctrl+I"), self, activated=self._toggle_drawer)
        QShortcut(QKeySequence("Ctrl+J"), self, activated=self._open_profile_manager)

    def _build_topbar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("TopBar")
        bar.setFixedHeight(54)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(10)

        # Brand mark
        logo_lbl = QLabel()
        logo_lbl.setPixmap(icons.render_pixmap("logo", "#0891B2", 20))
        layout.addWidget(logo_lbl)

        brand_col = QVBoxLayout()
        brand_col.setSpacing(0)
        brand_title = QLabel("Podline")
        brand_title.setObjectName("BrandTitle")
        brand_sub = QLabel(f"v{get_installed_version()}")
        brand_sub.setObjectName("BrandSub")
        brand_col.addWidget(brand_title)
        brand_col.addWidget(brand_sub)
        layout.addLayout(brand_col)

        layout.addSpacing(14)

        # Subtle vertical divider
        div = QFrame()
        div.setObjectName("TopBarDivider")
        div.setFixedWidth(1)
        div.setFixedHeight(26)
        layout.addWidget(div)
        layout.addSpacing(6)

        # Context selector
        ctx_lbl = QLabel("Context")
        ctx_lbl.setObjectName("Muted")
        layout.addWidget(ctx_lbl)
        self.context_combo = QComboBox()
        self.context_combo.setMinimumWidth(220)
        self.context_combo.setMaximumWidth(300)
        self.context_combo.view().setMinimumWidth(300)
        self.context_combo.currentIndexChanged.connect(self._on_context_changed)
        layout.addWidget(self.context_combo)

        layout.addSpacing(6)

        # Namespace selector (editable so devs can type known namespaces even without list RBAC)
        ns_lbl = QLabel("Namespace")
        ns_lbl.setObjectName("Muted")
        layout.addWidget(ns_lbl)
        self.ns_combo = QComboBox()
        self.ns_combo.setEditable(True)
        self.ns_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.ns_combo.setMinimumWidth(260)
        self.ns_combo.setMaximumWidth(360)
        self.ns_combo.view().setMinimumWidth(360)
        self.ns_combo.lineEdit().setPlaceholderText("Type namespace + Enter")
        self.ns_combo.lineEdit().returnPressed.connect(self._on_manual_namespace_entered)
        self.ns_combo.currentIndexChanged.connect(self._on_namespace_changed)
        layout.addWidget(self.ns_combo)

        layout.addStretch()

        self.status_badge = QLabel("●  Disconnected")
        self.status_badge.setObjectName("StatusPillDisconnected")
        self.status_badge.setFixedHeight(26)
        self.status_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status_badge, 0, Qt.AlignmentFlag.AlignVCenter)

        self.update_btn = QPushButton("")
        self.update_btn.setObjectName("GhostButton")
        self.update_btn.setFixedHeight(26)
        self.update_btn.setStyleSheet(
            "background-color: #ECFEFF; color: #0E7490; border: 1px solid #A5F3FC; "
            "border-radius: 13px; padding: 0 10px; font-size: 11px; font-weight: 700;"
        )
        self.update_btn.setToolTip("Delta code update available (no .exe download)")
        self.update_btn.clicked.connect(self._open_update_dialog)
        self.update_btn.setVisible(False)
        layout.addWidget(self.update_btn, 0, Qt.AlignmentFlag.AlignVCenter)

        self.theme_btn = QPushButton()
        self.theme_btn.setObjectName("GhostButton")
        self.theme_btn.setFixedSize(28, 28)
        self.theme_btn.setIconSize(QSize(14, 14))
        self.theme_btn.setToolTip("Switch Light / Dark theme")
        self.theme_btn.clicked.connect(self._toggle_theme)
        self._update_theme_btn_icon()
        layout.addWidget(self.theme_btn)

        self.disconnect_btn = QPushButton(" Disconnect")
        self.disconnect_btn.setIcon(icons.icon("power", "#9AA5B1", 12))
        self.disconnect_btn.setIconSize(QSize(12, 12))
        self.disconnect_btn.clicked.connect(self._disconnect)
        layout.addWidget(self.disconnect_btn)

        self.connect_btn = QPushButton(" Connections")
        self.connect_btn.setObjectName("PrimaryButton")
        self.connect_btn.setIcon(icons.icon("bastion", "#FFFFFF", 13))
        self.connect_btn.setIconSize(QSize(13, 13))
        self.connect_btn.clicked.connect(self._open_profile_manager)
        layout.addWidget(self.connect_btn)

        return bar

    def _build_sidebar(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("SidebarPanel")
        panel.setFixedWidth(168)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 6, 0, 0)
        layout.setSpacing(0)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)

        for section_name, keys in NAV_GROUPS:
            sec = QLabel(section_name)
            sec.setObjectName("NavSection")
            layout.addWidget(sec)
            for key in keys:
                spec = RESOURCE_SPEC_BY_KEY[key]
                btn = QPushButton(f"  {spec.label}")
                btn.setObjectName("NavItem")
                btn.setCheckable(True)
                btn.setIcon(icons.icon(key, "#6E7681", 14))
                btn.setIconSize(QSize(14, 14))
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.clicked.connect(lambda _c, k=key: self._select_resource_type(k))
                self.nav_group.addButton(btn)
                self._nav_buttons[key] = btn
                layout.addWidget(btn)

        self._nav_buttons["pods"].setChecked(True)
        self._nav_buttons["pods"].setIcon(
            icons.icon("pods", "#0891B2" if self._theme == "light" else "#22D3EE", 14)
        )

        layout.addStretch()

        # Footer hint inside sidebar
        footer = QFrame()
        footer.setObjectName("SidebarFooter")
        fl = QVBoxLayout(footer)
        fl.setContentsMargins(10, 8, 10, 10)
        fl.setSpacing(4)
        self.drawer_toggle_btn = QPushButton(" Inspector")
        self.drawer_toggle_btn.setObjectName("GhostButton")
        self.drawer_toggle_btn.setIcon(icons.icon("terminal", "#9AA5B1", 14))
        self.drawer_toggle_btn.setIconSize(QSize(14, 14))
        self.drawer_toggle_btn.clicked.connect(self._toggle_drawer)
        fl.addWidget(self.drawer_toggle_btn)
        layout.addWidget(footer)

        return panel

    def _build_welcome_page(self) -> QWidget:
        page = QFrame()
        page.setObjectName("ContentArea")
        outer = QVBoxLayout(page)
        outer.setContentsMargins(36, 36, 36, 36)
        outer.addStretch(1)

        card = QFrame()
        card.setObjectName("HeroCard")
        card.setMaximumWidth(640)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(40, 38, 40, 34)
        card_layout.setSpacing(14)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(icons.render_pixmap("logo", "#0891B2", 40))
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(icon_lbl)

        title = QLabel("Connect to a cluster")
        title.setObjectName("HeroTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(title)

        desc = QLabel(
            "Use a local kubeconfig or connect seamlessly through an SSH bastion host — "
            "remote kubeconfigs are fetched automatically."
        )
        desc.setWordWrap(True)
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        desc.setStyleSheet("color: #8B949E; font-size: 13px; line-height: 1.5;")
        card_layout.addWidget(desc)

        card_layout.addSpacing(8)

        # Quick-connect saved profiles list container
        self.quick_profiles_wrap = QWidget()
        self.quick_profiles_layout = QVBoxLayout(self.quick_profiles_wrap)
        self.quick_profiles_layout.setContentsMargins(0, 0, 0, 0)
        self.quick_profiles_layout.setSpacing(8)
        card_layout.addWidget(self.quick_profiles_wrap)

        cta_row = QHBoxLayout()
        cta_row.addStretch()
        cta_btn = QPushButton("  Manage Connections")
        cta_btn.setObjectName("PrimaryButton")
        cta_btn.setIcon(icons.icon("bastion", "#FFFFFF", 16))
        cta_btn.setIconSize(QSize(16, 16))
        cta_btn.setMinimumHeight(40)
        cta_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cta_btn.clicked.connect(self._open_profile_manager)
        cta_row.addWidget(cta_btn)
        cta_row.addStretch()
        card_layout.addLayout(cta_row)

        hints = QLabel("Local Kubeconfig  ·  Remote kubectl over SSH  ·  SSH Tunnel  ·  ProxyJump (-J)")
        hints.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hints.setStyleSheet("color: #6E7681; font-size: 11px; margin-top: 6px;")
        card_layout.addWidget(hints)

        center_row = QHBoxLayout()
        center_row.addStretch()
        center_row.addWidget(card)
        center_row.addStretch()
        outer.addLayout(center_row)
        outer.addStretch(2)
        return page

    def _rebuild_quick_profiles(self) -> None:
        while self.quick_profiles_layout.count():
            item = self.quick_profiles_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        profiles = self.store.load()
        if not profiles:
            return

        hdr = QLabel("QUICK CONNECT")
        hdr.setStyleSheet(
            "padding: 4px 2px 2px 2px; color: #6E7681; font-size: 10px; "
            "font-weight: 700; letter-spacing: 0.9px; border: none; background: transparent;"
        )
        self.quick_profiles_layout.addWidget(hdr)

        for p in profiles[:4]:
            row_card = QFrame()
            row_card.setObjectName("ProfileCard")
            rl = QHBoxLayout(row_card)
            rl.setContentsMargins(14, 10, 14, 10)

            ic = QLabel()
            ic.setPixmap(icons.render_pixmap("bastion", "#0891B2" if self._theme == "light" else "#22D3EE", 16))
            rl.addWidget(ic)

            info = QVBoxLayout()
            info.setSpacing(1)
            nm = QLabel(p.name)
            nm.setObjectName("ProfileCardTitle")
            sub = QLabel(f"{p.display_target()}  ·  {p.mode_label()}")
            sub.setStyleSheet("color: #8B949E; font-size: 11px;")
            info.addWidget(nm)
            info.addWidget(sub)
            rl.addLayout(info, 1)

            go = QPushButton("Connect")
            go.setCursor(Qt.CursorShape.PointingHandCursor)
            go.clicked.connect(lambda _c, prof=p: self._quick_connect(prof))
            rl.addWidget(go)

            self.quick_profiles_layout.addWidget(row_card)

    def _quick_connect(self, profile: ConnectionProfile) -> None:
        self._connect_profile(
            profile,
            password=self.secrets.get(profile.id, "server"),
            passphrase=self.secrets.get(profile.id, "passphrase"),
            jump_password=self.secrets.get(profile.id, "jump"),
        )

    def _build_workspace_page(self) -> QWidget:
        page = QFrame()
        page.setObjectName("ContentArea")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 16, 20, 14)
        layout.setSpacing(12)

        # Workspace Header Row
        hdr = QHBoxLayout()
        hdr.setSpacing(10)

        self.table_title = QLabel("Pods")
        self.table_title.setObjectName("PageTitle")
        hdr.addWidget(self.table_title)

        self.count_label = QLabel("0")
        self.count_label.setObjectName("CountPill")
        hdr.addWidget(self.count_label)

        self.tunnel_badge = QLabel("")
        self.tunnel_badge.setObjectName("TunnelPill")
        self.tunnel_badge.setVisible(False)
        hdr.addWidget(self.tunnel_badge)

        hdr.addStretch()

        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("Search resources... (Ctrl+K)")
        self.filter_edit.setMinimumWidth(230)
        self.filter_edit.setMaximumWidth(290)
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.addAction(
            icons.icon("search", "#6E7681", 15),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        self.filter_edit.textChanged.connect(self._apply_filter)
        hdr.addWidget(self.filter_edit)

        self.auto_refresh_check = QCheckBox("Auto 15s")
        self.auto_refresh_check.toggled.connect(self._toggle_auto_refresh)
        hdr.addWidget(self.auto_refresh_check)

        self.refresh_btn = QPushButton(" Refresh")
        self.refresh_btn.setIcon(icons.icon("refresh", "#C9D1D9", 12))
        self.refresh_btn.setIconSize(QSize(12, 12))
        self.refresh_btn.clicked.connect(self._refresh_resources)
        hdr.addWidget(self.refresh_btn)

        layout.addLayout(hdr)

        # Compact live status summary strip (populated for Pods/Nodes)
        self.summary_bar = QWidget()
        self.summary_layout = QHBoxLayout(self.summary_bar)
        self.summary_layout.setContentsMargins(0, 0, 0, 0)
        self.summary_layout.setSpacing(8)
        self.summary_bar.setVisible(False)
        layout.addWidget(self.summary_bar)

        # Sleek indeterminate loading bar for resource list fetches
        self.table_progress = QProgressBar()
        self.table_progress.setObjectName("ThinLoader")
        self.table_progress.setRange(0, 0)
        self.table_progress.setTextVisible(False)
        self.table_progress.setFixedHeight(3)
        self.table_progress.setVisible(False)
        layout.addWidget(self.table_progress)

        # Vertical splitter: table card + inspector drawer
        self.v_splitter = QSplitter(Qt.Orientation.Vertical)

        table_card = QFrame()
        table_card.setObjectName("TableCard")
        tc_layout = QVBoxLayout(table_card)
        tc_layout.setContentsMargins(1, 1, 1, 1)
        self.table = ResourceTable()
        self.table.set_theme(self._theme)
        self.table.row_selected.connect(self._on_row_selected)
        self.table.action_requested.connect(self._on_table_action)
        tc_layout.addWidget(self.table)
        self.v_splitter.addWidget(table_card)

        self.drawer = DetailDrawer()
        self.drawer.apply_yaml_requested.connect(self._apply_yaml)
        self.drawer.logs_refresh_requested.connect(self._fetch_logs)
        self.drawer.console_command_requested.connect(self._run_console_command)
        self.drawer.console_upload_requested.connect(self._upload_file_to_pod)
        self.drawer.console_download_requested.connect(self._download_file_from_pod)
        self.drawer.all_tabs_closed.connect(lambda: self.drawer.setVisible(False))
        # Stay hidden until the user right-clicks a resource and opens a tab.
        self.drawer.setVisible(False)
        self.v_splitter.addWidget(self.drawer)

        self.v_splitter.setStretchFactor(0, 3)
        self.v_splitter.setStretchFactor(1, 2)
        self.v_splitter.setSizes([470, 250])

        # Horizontal splitter: main workspace (table + bottom drawer) | right inspector sidebar
        self.h_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.h_splitter.addWidget(self.v_splitter)

        self.resource_sidebar = ResourceSidebar(theme=self._theme)
        self.resource_sidebar.close_requested.connect(self._close_sidebar)
        self.resource_sidebar.refresh_requested.connect(self._reload_sidebar)
        self.resource_sidebar.raw_yaml_requested.connect(
            lambda _k, name, ns: self._on_table_action("yaml", name, ns)
        )
        self.resource_sidebar.logs_requested.connect(
            lambda _k, name, ns: self._on_table_action("logs", name, ns)
        )
        self.resource_sidebar.console_requested.connect(
            lambda _k, name, ns: self._on_table_action("exec", name, ns)
        )
        self.resource_sidebar.delete_requested.connect(
            lambda _k, name, ns: self._on_table_action("delete", name, ns)
        )
        self.resource_sidebar.save_requested.connect(self._apply_sidebar_yaml)
        self.resource_sidebar.setVisible(False)
        self.h_splitter.addWidget(self.resource_sidebar)

        self.h_splitter.setStretchFactor(0, 1)
        self.h_splitter.setStretchFactor(1, 1)
        self.h_splitter.setSizes([600, 560])

        layout.addWidget(self.h_splitter, 1)
        return page

    def _build_statusbar(self) -> None:
        sb = QStatusBar()
        self.setStatusBar(sb)
        sb.showMessage("Ready")

    def _update_theme_btn_icon(self) -> None:
        if self._theme == "dark":
            self.theme_btn.setIcon(icons.icon("sun", "#9AA5B1", 14))
            self.theme_btn.setToolTip("Switch to Light theme")
        else:
            self.theme_btn.setIcon(icons.icon("moon", "#4B5563", 14))
            self.theme_btn.setToolTip("Switch to Dark theme")

    def _toggle_theme(self) -> None:
        self._theme = "light" if self._theme == "dark" else "dark"
        save_ui_theme(self._theme)
        app = QApplication.instance()
        if app is not None:
            _apply_theme_qss(app, self._theme)
        self.table.set_theme(self._theme)
        self.resource_sidebar.set_theme(self._theme)
        self._update_theme_btn_icon()

    def _select_resource_type(self, spec_key: str) -> None:
        for k, btn in self._nav_buttons.items():
            active = k == spec_key
            btn.setChecked(active)
            active_color = "#0891B2" if self._theme == "light" else "#22D3EE"
            inactive_color = "#64748B"
            btn.setIcon(icons.icon(k, active_color if active else inactive_color, 14))
        self._current_spec_key = spec_key
        spec = RESOURCE_SPEC_BY_KEY[spec_key]
        self.table_title.setText(spec.label)
        # Hide sidebar & cancel in-flight fetch without losing previous menu's saved item
        self._hide_sidebar_temporarily()
        show_ns_col = spec.namespaced and self._current_namespace == "__all__"
        cached = self._list_cache.get((self._current_namespace, spec_key))
        if cached is not None:
            # Stale-while-revalidate: show last known list immediately, refresh in background
            self.table.set_data(spec_key, spec.columns, cached, show_ns_col, self.filter_edit.text())
            self.count_label.setText(str(len(cached)))
            self.update_status_summary(spec_key, cached)
            saved = self._sidebar_state_by_type.get(spec_key)
            if saved and any(r_name == saved[0] and r_ns == saved[1] for r_name, r_ns, _c in cached):
                self._selected_name, self._selected_ns = saved
                self.table._select_by_resource(saved[0], saved[1])
                self._load_sidebar_for(spec_key, saved[0], saved[1])
        else:
            # First visit: clear stale rows from the previous menu while loading
            self.table.set_data(spec_key, spec.columns, [], show_ns_col, "")
            self.count_label.setText("…")
            self.summary_bar.setVisible(False)
        if self.client.is_connected:
            self._refresh_resources()
        else:
            self.table_progress.setVisible(False)
            self.count_label.setText("0")

    def _hide_sidebar_temporarily(self) -> None:
        self._sidebar_req_id += 1
        self._selected_name = ""
        self._selected_ns = ""
        self.resource_sidebar.setVisible(False)

    def _close_sidebar(self) -> None:
        self._sidebar_state_by_type.pop(self._current_spec_key, None)
        self._hide_sidebar_temporarily()
        self.table.clearSelection()
        self.table.setCurrentCell(-1, -1)

    def _check_updates_silently(self) -> None:
        def _on_ok(plan: UpdatePlan) -> None:
            if plan.has_update and not plan.incompatible_base:
                self._pending_update = plan
                self.update_btn.setText(f"↑ v{plan.remote_version}")
                self.update_btn.setToolTip(
                    f"Update available: {len(plan.files_to_download)} file(s), {plan.size_kb:.1f} KB"
                )
                self.update_btn.setVisible(True)

        self._run_async(check_for_updates, _on_ok, on_err=lambda _e: None)

    def _open_update_dialog(self) -> None:
        if self._pending_update is None:
            return
        dlg = UpdateDialog(self._pending_update, self)
        dlg.exec()

    def _toggle_drawer(self) -> None:
        if not self.drawer.has_tabs():
            self.drawer.setVisible(False)
            self.statusBar().showMessage(
                "No inspector tabs open. Right-click a resource and choose Describe, YAML, Logs, or Console."
            )
            return
        self.drawer.setVisible(not self.drawer.isVisible())

    def _run_async(self, fn, on_ok, on_err=None, status_msg: str = "") -> None:
        if status_msg:
            self.statusBar().showMessage(status_msg)
        worker = FunctionWorker(fn)
        self._active_workers.add(worker)

        def _cleanup():
            self._active_workers.discard(worker)

        def _ok(result):
            _cleanup()
            on_ok(result)

        def _err(msg: str):
            _cleanup()
            if on_err:
                on_err(msg)
            else:
                self.statusBar().showMessage(f"Error: {msg}")
                QMessageBox.warning(self, "Operation Failed", msg)

        worker.signals.finished.connect(_ok)
        worker.signals.error.connect(_err)
        self.pool.start(worker)

    def _set_connected_ui(self, connected: bool) -> None:
        self.disconnect_btn.setVisible(connected)
        self.context_combo.setEnabled(connected)
        self.ns_combo.setEnabled(connected)
        self.refresh_btn.setEnabled(connected)
        self.auto_refresh_check.setEnabled(connected)
        self.drawer_toggle_btn.setEnabled(connected)
        if connected:
            self.stack.setCurrentIndex(1)
            self.status_badge.setText("●  Connected")
            self.status_badge.setObjectName("StatusPillConnected")
            self.tunnel_badge.setText(self.client.tunnel_info)
            self.tunnel_badge.setVisible(bool(self.client.tunnel_info))
        else:
            self.stack.setCurrentIndex(0)
            self.status_badge.setText("●  Disconnected")
            self.status_badge.setObjectName("StatusPillDisconnected")
            self.tunnel_badge.setVisible(False)
            self._auto_timer.stop()
            self.auto_refresh_check.setChecked(False)
            self._rebuild_quick_profiles()
        self.status_badge.style().unpolish(self.status_badge)
        self.status_badge.style().polish(self.status_badge)

    def _open_profile_manager(self) -> None:
        selected_id = self._active_profile.id if self._active_profile else ""
        dlg = ProfileManagerDialog(self.store, self, selected_id=selected_id)
        if dlg.exec() == ProfileManagerDialog.DialogCode.Accepted and dlg.chosen_profile:
            self._connect_profile(
                dlg.chosen_profile,
                password=dlg.chosen_password,
                passphrase=dlg.chosen_passphrase,
                jump_password=dlg.chosen_jump_password,
            )
        else:
            self._rebuild_quick_profiles()

    def _connect_profile(
        self,
        profile: ConnectionProfile,
        password: Optional[str] = None,
        passphrase: Optional[str] = None,
        jump_password: Optional[str] = None,
    ) -> None:
        self._active_profile = profile
        self.connect_btn.setEnabled(False)
        self.statusBar().showMessage(f"Connecting to {profile.display_target()}...")

        def _do_connect():
            return self.client.connect(
                profile,
                password=password,
                key_passphrase=passphrase,
                jump_password=jump_password,
            )

        def _on_ok(result):
            self.connect_btn.setEnabled(True)
            current_ctx, endpoints = result
            self._populate_contexts(current_ctx, endpoints)
            self._set_connected_ui(True)
            self.statusBar().showMessage(f"Connected · {self.client.tunnel_info}")
            preferred_ns = (
                load_last_namespace(profile.id)
                or profile.default_namespace
                or "default"
            )
            self._load_namespaces(preferred=preferred_ns)
            self._last_activity = time.monotonic()

        def _on_err(msg: str):
            self.connect_btn.setEnabled(True)
            self._set_connected_ui(False)
            self.statusBar().showMessage("Connection failed.")
            QMessageBox.critical(self, "Connection Failed", f"Could not connect:\n\n{msg}")

        self._run_async(_do_connect, _on_ok, _on_err)

    def _disconnect(self) -> None:
        self.client.disconnect()
        self.context_combo.blockSignals(True)
        self.context_combo.clear()
        self.context_combo.blockSignals(False)
        self.ns_combo.blockSignals(True)
        self.ns_combo.clear()
        self.ns_combo.blockSignals(False)
        self.table.set_data(self._current_spec_key, [], [])
        self.count_label.setText("0")
        self.drawer.close_all_tabs()
        self.drawer.setVisible(False)
        self._sidebar_state_by_type.clear()
        self._list_cache.clear()
        self._hide_sidebar_temporarily()
        self._set_connected_ui(False)
        self.statusBar().showMessage("Disconnected.")

    def _populate_contexts(self, current_ctx: str, endpoints: List[ClusterEndpoint]) -> None:
        self.context_combo.blockSignals(True)
        self.context_combo.clear()
        target_idx = 0
        for idx, ep in enumerate(endpoints):
            self.context_combo.addItem(ep.context_name, ep.context_name)
            if ep.context_name == current_ctx:
                target_idx = idx
        self.context_combo.setCurrentIndex(target_idx)
        self.context_combo.blockSignals(False)

    def _known_namespaces_for_active(self, preferred: str = "") -> List[str]:
        seen = set()
        result: List[str] = []
        candidates: List[str] = []
        if preferred and preferred != "__all__":
            candidates.append(preferred)
        if self._active_profile:
            if self._active_profile.default_namespace:
                candidates.append(self._active_profile.default_namespace)
            candidates.extend(self._active_profile.parsed_known_namespaces())
        for ep in self.client.contexts:
            if ep.context_name == self.client.current_context and ep.namespace:
                candidates.append(ep.namespace)
        if not candidates:
            candidates.append("default")
        for ns in candidates:
            ns_clean = ns.strip()
            if ns_clean and ns_clean not in seen:
                seen.add(ns_clean)
                result.append(ns_clean)
        return result

    def _remember_known_namespace(self, ns: str) -> None:
        if not self._active_profile or not ns or ns == "__all__":
            return
        existing = self._active_profile.parsed_known_namespaces()
        if ns in existing:
            return
        existing.append(ns)
        self._active_profile.known_namespaces = ", ".join(existing)
        # Only persist if profile already exists in store
        saved_ids = {p.id for p in self.store.load()}
        if self._active_profile.id in saved_ids:
            self.store.upsert(self._active_profile)

    def _load_namespaces(self, preferred: str = "default") -> None:
        def _populate(namespaces: List[str], restricted: bool = False) -> None:
            self.ns_combo.blockSignals(True)
            self.ns_combo.clear()
            merged = list(dict.fromkeys(
                [ns for ns in namespaces if ns] + self._known_namespaces_for_active(preferred)
            ))
            for ns in merged:
                self.ns_combo.addItem(ns, ns)
            if not restricted:
                self.ns_combo.addItem("All Namespaces", "__all__")
            idx = self.ns_combo.findData(preferred)
            if idx < 0:
                idx = self.ns_combo.findData("default")
            if idx < 0:
                idx = 0
            self.ns_combo.setCurrentIndex(idx)
            self._current_namespace = str(self.ns_combo.currentData() or merged[0] or "default")
            self.ns_combo.blockSignals(False)
            if restricted:
                self.statusBar().showMessage(
                    f"Namespace listing restricted (RBAC) — using '{self._current_namespace}'. "
                    "Type any known namespace above and press Enter."
                )
            self._refresh_resources()

        def _on_ok(namespaces: List[str]):
            _populate(namespaces, restricted=False)

        def _on_err(_msg: str):
            # Dev RBAC often blocks `get namespaces` while allowing access to specific namespaces.
            _populate([], restricted=True)

        self._run_async(self.client.list_namespaces, _on_ok, _on_err, "Loading namespaces...")

    def _revert_namespace_combo_text(self) -> None:
        idx = self.ns_combo.findData(self._current_namespace)
        self.ns_combo.blockSignals(True)
        if idx >= 0:
            self.ns_combo.setCurrentIndex(idx)
        else:
            self.ns_combo.setEditText(self._current_namespace)
        self.ns_combo.blockSignals(False)

    def _on_manual_namespace_entered(self) -> None:
        if not self.client.is_connected:
            return
        typed = self.ns_combo.currentText().strip()
        if not typed:
            self._revert_namespace_combo_text()
            return
        if typed.lower() == "all namespaces":
            typed = "__all__"

        # Already verified in dropdown -> switch directly.
        existing_idx = self.ns_combo.findData(typed)
        if existing_idx >= 0:
            self.ns_combo.setCurrentIndex(existing_idx)
            return

        # Verify format & cluster access BEFORE adding or saving!
        self.ns_combo.setEnabled(False)

        def _on_ok(result):
            self.ns_combo.setEnabled(True)
            allowed, reason = result
            if not allowed:
                self._revert_namespace_combo_text()
                self.statusBar().showMessage(f"Namespace '{typed}' not added: {reason}")
                QMessageBox.warning(
                    self,
                    "Namespace Unavailable",
                    f"Cannot access namespace '{typed}':\n\n{reason}",
                )
                return

            self.ns_combo.blockSignals(True)
            idx = self.ns_combo.findData(typed)
            if idx < 0:
                self.ns_combo.insertItem(0, typed, typed)
                idx = 0
            self.ns_combo.setCurrentIndex(idx)
            self.ns_combo.blockSignals(False)
            self._current_namespace = typed
            pid = self._active_profile.id if self._active_profile else ""
            save_last_namespace(typed, pid)
            self._remember_known_namespace(typed)
            self.statusBar().showMessage(f"Added verified namespace '{typed}'.")
            self._refresh_resources()

        def _on_err(msg: str):
            self.ns_combo.setEnabled(True)
            self._revert_namespace_combo_text()
            self.statusBar().showMessage(f"Failed to verify namespace '{typed}': {msg}")
            QMessageBox.warning(
                self,
                "Namespace Check Failed",
                f"Could not verify access to namespace '{typed}':\n\n{msg}",
            )

        self._run_async(
            lambda: self.client.verify_namespace_access(typed),
            _on_ok,
            _on_err,
            f"Checking access to namespace '{typed}'...",
        )

    def _on_context_changed(self, _idx: int) -> None:
        if not self.client.is_connected:
            return
        ctx = self.context_combo.currentData()
        if not ctx or ctx == self.client.current_context:
            return

        def _do_switch():
            self.client.switch_context(str(ctx))
            return self.client.tunnel_info

        def _on_ok(info: str):
            self.tunnel_badge.setText(info)
            self._list_cache.clear()
            self._sidebar_state_by_type.clear()
            self._load_namespaces(preferred=self._current_namespace or "default")

        self._run_async(_do_switch, _on_ok, status_msg=f"Switching context to {ctx}...")

    def eventFilter(self, obj, event) -> bool:
        if event.type() in (
            QEvent.Type.MouseButtonPress,
            QEvent.Type.KeyPress,
            QEvent.Type.Wheel,
        ):
            self._last_activity = time.monotonic()
        return super().eventFilter(obj, event)

    def _check_idle_disconnect(self) -> None:
        if not self.client.is_connected:
            return
        idle_secs = time.monotonic() - self._last_activity
        if idle_secs >= IDLE_DISCONNECT_SECONDS:
            self._close_sidebar()
            self._disconnect()
            self.statusBar().showMessage(
                f"Auto-disconnected after {IDLE_DISCONNECT_MINUTES} min of inactivity."
            )

    def _on_namespace_changed(self, _idx: int) -> None:
        if not self.client.is_connected:
            return
        ns = self.ns_combo.currentData()
        if ns:
            self._current_namespace = str(ns)
            pid = self._active_profile.id if self._active_profile else ""
            save_last_namespace(self._current_namespace, pid)
            self._sidebar_state_by_type.clear()
            self._hide_sidebar_temporarily()
            self._refresh_resources()

    def _toggle_auto_refresh(self, checked: bool) -> None:
        if checked and self.client.is_connected:
            self._auto_timer.start()
        else:
            self._auto_timer.stop()

    def _apply_filter(self, text: str) -> None:
        self.table.apply_filter(text)

    def _refresh_resources(self) -> None:
        if not self.client.is_connected:
            return
        self._list_req_id += 1
        req_id = self._list_req_id
        spec_key = self._current_spec_key
        spec = RESOURCE_SPEC_BY_KEY[spec_key]
        ns = self._current_namespace
        show_ns_col = spec.namespaced and ns == "__all__"

        self.table_progress.setVisible(True)

        def _on_ok(rows):
            self._list_cache[(ns, spec_key)] = list(rows)
            if req_id != self._list_req_id or spec_key != self._current_spec_key:
                return
            self.table_progress.setVisible(False)
            self.table.set_data(spec_key, spec.columns, rows, show_ns_col, self.filter_edit.text())
            self.count_label.setText(str(len(rows)))
            self.update_status_summary(spec_key, rows)
            self.statusBar().showMessage(f"Loaded {len(rows)} {spec.label} · {self.client.tunnel_info}")
            # Restore this resource menu's previously opened sidebar if it still exists
            saved = self._sidebar_state_by_type.get(spec_key)
            if saved:
                s_name, s_ns = saved
                exists = any(r_name == s_name and r_ns == s_ns for r_name, r_ns, _cols in rows)
                if exists:
                    self._selected_name = s_name
                    self._selected_ns = s_ns
                    self.table._select_by_resource(s_name, s_ns)
                    if not self.resource_sidebar.isVisible():
                        self._load_sidebar_for(spec_key, s_name, s_ns)
                else:
                    self._sidebar_state_by_type.pop(spec_key, None)
                    self._hide_sidebar_temporarily()

        def _on_err(err: str):
            if req_id != self._list_req_id:
                return
            self.table_progress.setVisible(False)
            self.count_label.setText("0")
            self.statusBar().showMessage(f"Error loading {spec.label}: {err}")
            QMessageBox.warning(self, f"Failed to load {spec.label}", str(err))

        self._run_async(
            lambda: self.client.list_resources(spec_key, ns),
            _on_ok,
            on_err=_on_err,
            status_msg=f"Fetching {spec.label}...",
        )

    def update_status_summary(self, spec_key: str, rows) -> None:
        while self.summary_layout.count():
            item = self.summary_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        if spec_key not in ("pods", "nodes") or not rows:
            self.summary_bar.setVisible(False)
            return

        healthy = pending = issues = completed = 0
        for _name, _ns, cols in rows:
            status = (cols[1] if len(cols) > 1 else "").split(",")[0].strip().lower()
            if status in ("running", "ready", "active"):
                healthy += 1
            elif status in ("completed", "succeeded"):
                completed += 1
            elif status in ("pending", "containercreating", "terminating"):
                pending += 1
            else:
                issues += 1

        if self._theme == "light":
            chips = [
                (f"●  {healthy} Healthy", "#ECFDF5", "#A7F3D0", "#047857"),
                (f"●  {pending} Pending", "#FFFBEB", "#FDE68A", "#B45309"),
                (f"●  {issues} Issues", "#FEF2F2", "#FECACA", "#B91C1C"),
            ]
            if completed:
                chips.insert(1, (f"●  {completed} Completed", "#EFF6FF", "#BFDBFE", "#1D4ED8"))
        else:
            chips = [
                (f"●  {healthy} Healthy", "#0D281E", "#1B5E3F", "#4ADE80"),
                (f"●  {pending} Pending", "#2B210B", "#714D0D", "#FBBF24"),
                (f"●  {issues} Issues", "#2D1418", "#7F1D1D", "#F87171"),
            ]
            if completed:
                chips.insert(1, (f"●  {completed} Completed", "#0F2038", "#1E40AF", "#60A5FA"))

        for text, bg, border, fg in chips:
            pill = QLabel(text)
            pill.setStyleSheet(
                f"background-color: {bg}; color: {fg}; border: 1px solid {border}; "
                "border-radius: 10px; padding: 3px 10px; font-size: 11px; font-weight: 600;"
            )
            self.summary_layout.addWidget(pill)
        self.summary_layout.addStretch()
        self.summary_bar.setVisible(True)

    def _on_row_selected(self, name: str, ns: str) -> None:
        self._selected_name = name
        resolved_ns = ns or ("" if self._current_namespace == "__all__" else self._current_namespace)
        self._selected_ns = resolved_ns
        if not name or not self.client.is_connected:
            return
        self._sidebar_state_by_type[self._current_spec_key] = (name, resolved_ns)
        self._load_sidebar_for(self._current_spec_key, name, resolved_ns)

    def _reload_sidebar(self) -> None:
        if self._selected_name and self.client.is_connected:
            self.client.invalidate_caches()
            self._load_sidebar_for(self._current_spec_key, self._selected_name, self._selected_ns)

    def _load_sidebar_for(self, spec_key: str, name: str, ns: str) -> None:
        self._sidebar_req_id += 1
        req_id = self._sidebar_req_id
        self.resource_sidebar.setVisible(True)
        self.resource_sidebar.set_loading(spec_key, name, ns)

        def _on_primary_ok(obj: dict) -> None:
            if req_id != self._sidebar_req_id or not self.resource_sidebar.isVisible():
                return
            # Render the resource immediately after 1 round-trip!
            self.resource_sidebar.set_details(
                spec_key,
                name,
                ns,
                obj,
                [],
                [],
                still_loading_extras=True,
            )
            self.statusBar().showMessage(f"Loaded {name} · fetching events & services...")

            # Fetch events + cached services in the background without blocking the UI
            def _on_extras_ok(extras: dict) -> None:
                if req_id != self._sidebar_req_id or not self.resource_sidebar.isVisible():
                    return
                self.resource_sidebar.update_enrichment(
                    extras["events"],
                    extras["services"],
                )
                self.statusBar().showMessage(f"Inspected {name}")

            def _on_extras_err(_err: str) -> None:
                if req_id != self._sidebar_req_id or not self.resource_sidebar.isVisible():
                    return
                self.resource_sidebar.loading_bar.setVisible(False)

            self._run_async(
                lambda: self.client.get_resource_enrichment(spec_key, name, ns, obj),
                _on_extras_ok,
                on_err=_on_extras_err,
            )

        def _on_err(err: str) -> None:
            if req_id != self._sidebar_req_id or not self.resource_sidebar.isVisible():
                return
            self.resource_sidebar.set_error(err)
            self.statusBar().showMessage(f"Inspector error: {err}")

        self._run_async(
            lambda: self.client.get_resource_json(spec_key, name, ns),
            _on_primary_ok,
            on_err=_on_err,
            status_msg=f"Inspecting {name}...",
        )

    def _apply_sidebar_yaml(self, yaml_text: str) -> None:
        def _on_ok(msg: str) -> None:
            self.statusBar().showMessage(msg)
            self._refresh_resources()
            self._reload_sidebar()

        def _on_err(err: str) -> None:
            QMessageBox.warning(self, "Apply Failed", str(err))
            self.statusBar().showMessage(f"Apply failed: {err}")

        self._run_async(
            lambda: self.client.apply_yaml(yaml_text),
            _on_ok,
            on_err=_on_err,
            status_msg="Applying changes...",
        )

    def _on_table_action(self, action: str, name: str, ns: str) -> None:
        self._selected_name = name
        resolved_ns = ns or ("" if self._current_namespace == "__all__" else self._current_namespace)
        self._selected_ns = resolved_ns

        if action == "describe":
            tab = self.drawer.open_describe_tab(self._current_spec_key, name, resolved_ns)
            self.drawer.setVisible(True)
            spec_key = self._current_spec_key
            self._run_async(
                lambda: self.client.describe_resource(spec_key, name, resolved_ns),
                lambda txt: tab.set_text(txt),
                on_err=lambda err: (
                    tab.view.setPlaceholderText(f"Could not load describe output: {err}"),
                    self.statusBar().showMessage(f"Error: {err}"),
                ),
                status_msg=f"Describing {name}...",
            )
        elif action == "yaml":
            tab = self.drawer.open_yaml_tab(self._current_spec_key, name, resolved_ns)
            self.drawer.setVisible(True)
            spec_key = self._current_spec_key
            self._run_async(
                lambda: self.client.get_yaml(spec_key, name, resolved_ns),
                lambda txt: tab.set_text(txt),
                on_err=lambda err: (
                    tab.view.setPlaceholderText(f"Could not load YAML: {err}"),
                    self.statusBar().showMessage(f"Error: {err}"),
                ),
                status_msg=f"Loading YAML for {name}...",
            )
        elif action == "logs":
            tab = self.drawer.open_logs_tab(name, resolved_ns)
            self.drawer.setVisible(True)
            tail, prev, since, since_time, until_time, ts = tab.current_params()
            self._fetch_logs(name, resolved_ns, tail, prev, since, since_time, until_time, ts)
        elif action == "exec":
            self.drawer.open_console_tab(name, resolved_ns)
            self.drawer.setVisible(True)
        elif action == "scale":
            val, ok = QInputDialog.getInt(
                self, "Scale Deployment", f"New replica count for '{name}':", 1, 0, 500
            )
            if ok:
                self._run_async(
                    lambda: self.client.scale_deployment(name, resolved_ns, val),
                    lambda msg: (self.statusBar().showMessage(msg), self._refresh_resources()),
                    status_msg=f"Scaling {name} to {val}...",
                )
        elif action == "restart":
            confirm = QMessageBox.question(
                self, "Rollout Restart", f"Trigger rollout restart for '{name}'?"
            )
            if confirm == QMessageBox.StandardButton.Yes:
                self._run_async(
                    lambda: self.client.rollout_restart(self._current_spec_key, name, resolved_ns),
                    lambda msg: (self.statusBar().showMessage(msg), self._refresh_resources()),
                    status_msg=f"Restarting {name}...",
                )
        elif action == "delete":
            confirm = QMessageBox.question(
                self,
                "Delete Resource",
                f"Delete {self._current_spec_key} '{name}'"
                + (f" in namespace '{resolved_ns}'" if resolved_ns else "")
                + "?",
            )
            if confirm == QMessageBox.StandardButton.Yes:
                self._run_async(
                    lambda: self.client.delete_resource(self._current_spec_key, name, resolved_ns),
                    lambda msg: (
                        self.resource_sidebar.setVisible(False)
                        if self._selected_name == name
                        else None,
                        self.statusBar().showMessage(msg),
                        self._refresh_resources(),
                    ),
                    status_msg=f"Deleting {name}...",
                )

    def _apply_yaml(self, yaml_text: str) -> None:
        if not self.client.is_connected or not yaml_text.strip():
            return
        confirm = QMessageBox.question(
            self, "Apply YAML", "Apply the edited YAML manifest to the active cluster?"
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        self._run_async(
            lambda: self.client.apply_yaml(yaml_text),
            lambda msg: (self.statusBar().showMessage(msg), self._refresh_resources()),
            status_msg="Applying YAML manifest...",
        )

    def _fetch_logs(
        self,
        name: str,
        ns: str,
        tail: int,
        previous: bool,
        since: str = "",
        since_time: str = "",
        _until_time: str = "",
        timestamps: bool = False,
    ) -> None:
        tab = self.drawer.open_logs_tab(name, ns)
        tab.set_loading()
        self._run_async(
            lambda: self.client.get_logs(
                name,
                ns,
                tail=tail,
                previous=previous,
                since=since,
                since_time=since_time,
                timestamps=timestamps,
            ),
            lambda txt: tab.set_logs(txt),
            on_err=lambda err: (
                tab.set_error(err),
                self.statusBar().showMessage(f"Error loading logs: {err}"),
            ),
            status_msg=f"Fetching logs for {name}...",
        )

    def _run_console_command(self, name: str, ns: str, cmd: str, container: str = "") -> None:
        tab = self.drawer.get_console_tab(name, ns)
        if tab is None:
            return
        cwd_before = tab.terminal.get_cwd()

        def _on_ok(result):
            out, new_cwd, exit_code = result
            tab.terminal.finish_command(out, new_cwd, exit_code)
            self.statusBar().showMessage(f"Console · {name}:{new_cwd} (exit {exit_code})")

        def _on_err(err: str):
            tab.terminal.finish_command(err, cwd_before, exit_code=1)

        self._run_async(
            lambda: self.client.exec_console_command(name, ns, cmd, cwd=cwd_before, container=container),
            _on_ok,
            _on_err,
            status_msg=f"Running command in {name}...",
        )

    def _upload_file_to_pod(self, name: str, ns: str, container: str = "") -> None:
        tab = self.drawer.get_console_tab(name, ns)
        if tab is None:
            return
        local_path, _ = QFileDialog.getOpenFileName(self, "Select Local File to Upload")
        if not local_path:
            return
        from pathlib import Path
        cwd = tab.terminal.get_cwd().rstrip("/") or "/"
        filename = Path(local_path).name
        default_remote = f"/{filename}" if cwd == "/" else f"{cwd}/{filename}"
        remote_path, ok = QInputDialog.getText(
            self,
            "Upload Destination in Pod",
            f"Target path inside '{name}':",
            text=default_remote,
        )
        remote_path = remote_path.strip()
        if not ok or not remote_path:
            return
        tab.terminal.append_notice("UPLOAD", f"Uploading {filename} → {name}:{remote_path} ...")

        def _on_ok(size_bytes: int):
            kb = size_bytes / 1024.0
            tab.terminal.append_notice("UPLOAD", f"Done ({kb:.1f} KB) → {name}:{remote_path}")
            self.statusBar().showMessage(f"Uploaded {filename} to {name}:{remote_path}")

        def _on_err(err: str):
            tab.terminal.append_notice("UPLOAD", f"Failed: {err}", is_error=True)

        self._run_async(
            lambda: self.client.upload_file_to_pod(name, ns, local_path, remote_path, container=container),
            _on_ok,
            _on_err,
            status_msg=f"Uploading {filename} to {name}...",
        )

    def _download_file_from_pod(self, name: str, ns: str, container: str = "") -> None:
        tab = self.drawer.get_console_tab(name, ns)
        if tab is None:
            return
        cwd = tab.terminal.get_cwd().rstrip("/") or "/"
        default_remote = "/" if cwd == "/" else f"{cwd}/"
        remote_path, ok = QInputDialog.getText(
            self,
            "Download File from Pod",
            f"Source file path inside '{name}':",
            text=default_remote,
        )
        remote_path = remote_path.strip()
        if not ok or not remote_path or remote_path.endswith("/"):
            return
        suggested_name = remote_path.rsplit("/", 1)[-1]
        local_path, _ = QFileDialog.getSaveFileName(self, "Save Downloaded File As", suggested_name)
        if not local_path:
            return
        tab.terminal.append_notice("DOWNLOAD", f"Downloading {name}:{remote_path} → {local_path} ...")

        def _on_ok(size_bytes: int):
            kb = size_bytes / 1024.0
            tab.terminal.append_notice("DOWNLOAD", f"Done ({kb:.1f} KB) → {local_path}")
            self.statusBar().showMessage(f"Downloaded {remote_path} to {local_path}")

        def _on_err(err: str):
            tab.terminal.append_notice("DOWNLOAD", f"Failed: {err}", is_error=True)

        self._run_async(
            lambda: self.client.download_file_from_pod(name, ns, remote_path, local_path, container=container),
            _on_ok,
            _on_err,
            status_msg=f"Downloading {remote_path} from {name}...",
        )

    def closeEvent(self, event) -> None:
        self._auto_timer.stop()
        self.client.disconnect()
        super().closeEvent(event)
