"""Slide-out structured Resource Inspector Sidebar with compact header and full UI editing.

Opens on row click to display a clean UI breakdown of any Kubernetes resource:
overview, CPU/memory requests & limits, containers (image, pull policy, command/args,
ports, env vars), related services, service/ingress networking, ConfigMap/Secret data,
labels/annotations, conditions, and live events.

Fields are read-only until the user clicks the **Edit** icon button. Raw YAML editing
remains one click away via the **Raw YAML (`</>`)** icon button.
"""

from __future__ import annotations

import base64
import copy
import shlex
from typing import Any, Callable, Dict, List, Optional, Tuple

import yaml
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.k8s_client import _format_age
from app.ui import icons


def _status_summary(spec_key: str, obj: dict) -> Tuple[str, str]:
    """Return (label, tone) where tone is 'ok' | 'warn' | 'err' | 'info'."""
    status = obj.get("status") or {}
    if spec_key == "pods":
        phase = str(status.get("phase") or "Unknown")
        p = phase.lower()
        if p == "running":
            return phase, "ok"
        if p in ("succeeded", "completed"):
            return phase, "info"
        if p == "pending":
            return phase, "warn"
        return phase, "err"
    if spec_key in ("deployments", "statefulsets"):
        desired = int((obj.get("spec") or {}).get("replicas") or 0)
        ready = int(status.get("readyReplicas") or 0)
        if desired == 0:
            return "0/0", "info"
        return (f"{ready}/{desired} Ready", "ok" if ready >= desired else "warn")
    if spec_key == "daemonsets":
        desired = int(status.get("desiredNumberScheduled") or 0)
        ready = int(status.get("numberReady") or 0)
        return (f"{ready}/{desired} Ready", "ok" if ready >= desired else "warn")
    if spec_key == "nodes":
        for cond in status.get("conditions") or []:
            if cond.get("type") == "Ready":
                return ("Ready", "ok") if cond.get("status") == "True" else ("NotReady", "err")
        return "Unknown", "warn"
    if spec_key == "services":
        return str((obj.get("spec") or {}).get("type") or "ClusterIP"), "info"
    if spec_key == "namespaces":
        phase = str(status.get("phase") or "Active")
        return phase, ("ok" if phase.lower() == "active" else "warn")
    return str(obj.get("kind") or spec_key.title()), "info"


def _tone_colors(tone: str, theme: str) -> Tuple[str, str, str]:
    if theme == "light":
        return {
            "ok": ("#ECFDF5", "#A7F3D0", "#047857"),
            "warn": ("#FFFBEB", "#FDE68A", "#B45309"),
            "err": ("#FEF2F2", "#FECACA", "#B91C1C"),
            "info": ("#ECFEFF", "#A5F3FC", "#0E7490"),
        }.get(tone, ("#F1F5F9", "#E2E8F0", "#475569"))
    return {
        "ok": ("#0D281E", "#1B5E3F", "#4ADE80"),
        "warn": ("#2B210B", "#714D0D", "#FBBF24"),
        "err": ("#2D1418", "#7F1D1D", "#F87171"),
        "info": ("#0B2A36", "#155E75", "#22D3EE"),
    }.get(tone, ("#1E293B", "#334155", "#CBD5E1"))


def _clean_for_apply(obj: dict) -> dict:
    clean = copy.deepcopy(obj)
    clean.pop("status", None)
    meta = clean.get("metadata")
    if isinstance(meta, dict):
        for k in (
            "managedFields",
            "resourceVersion",
            "uid",
            "creationTimestamp",
            "generation",
            "selfLink",
        ):
            meta.pop(k, None)
        ann = meta.get("annotations")
        if isinstance(ann, dict):
            ann.pop("kubectl.kubernetes.io/last-applied-configuration", None)
    return clean


def _get_pod_template_spec(spec_key: str, obj: dict) -> Optional[dict]:
    if spec_key == "pods":
        return obj.get("spec")
    if spec_key in ("deployments", "statefulsets", "daemonsets"):
        return ((obj.get("spec") or {}).get("template") or {}).get("spec")
    return None


def _parse_cmd_line(text: str) -> List[str]:
    s = text.strip()
    if not s:
        return []
    try:
        return shlex.split(s)
    except ValueError:
        return s.split()


def _format_cmd_line(items: Optional[List[str]]) -> str:
    if not items:
        return ""
    return " ".join(shlex.quote(str(x)) for x in items)


def _try_int(val: str) -> Any:
    s = val.strip()
    try:
        return int(s)
    except ValueError:
        return s


class _KVEditor(QWidget):
    """Key/value list supporting read-only chips, masking, multiline values, and add/remove."""

    def __init__(
        self,
        data: Dict[str, str],
        editing: bool,
        masked: bool = False,
        allow_multiline: bool = False,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._masked = masked
        self._revealed = False
        self._allow_multiline = allow_multiline
        self._rows: List[Tuple[QLineEdit, QWidget, QWidget]] = []

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(5)

        if not editing:
            if not data:
                empty = QLabel("None")
                empty.setObjectName("Muted")
                self._layout.addWidget(empty)
                return
            for k, v in data.items():
                row = QFrame()
                row.setObjectName("SidebarKVRow")
                rl = QHBoxLayout(row)
                rl.setContentsMargins(8, 4, 8, 4)
                rl.setSpacing(8)
                kl = QLabel(str(k))
                kl.setObjectName("SidebarKey")
                kl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                vl = QLabel("••••••••" if masked else str(v))
                vl.setObjectName("SidebarVal")
                vl.setWordWrap(True)
                vl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                vl.setProperty("rawValue", str(v))
                rl.addWidget(kl, 0, Qt.AlignmentFlag.AlignTop)
                rl.addWidget(vl, 1, Qt.AlignmentFlag.AlignTop)
                self._layout.addWidget(row)
            if masked:
                toggle = QPushButton("Show values")
                toggle.setObjectName("GhostButton")
                toggle.clicked.connect(lambda: self._toggle_reveal(toggle))
                self._layout.addWidget(toggle, 0, Qt.AlignmentFlag.AlignLeft)
        else:
            for k, v in data.items():
                self._add_edit_row(str(k), str(v))
            add_btn = QPushButton("+ Add entry")
            add_btn.setObjectName("GhostButton")
            add_btn.clicked.connect(lambda: self._add_edit_row("", "", before_btn=add_btn))
            self._layout.addWidget(add_btn, 0, Qt.AlignmentFlag.AlignLeft)

    def _toggle_reveal(self, btn: QPushButton) -> None:
        self._revealed = not self._revealed
        btn.setText("Hide values" if self._revealed else "Show values")
        for lbl in self.findChildren(QLabel, "SidebarVal"):
            raw = lbl.property("rawValue")
            if raw is not None:
                lbl.setText(str(raw) if self._revealed else "••••••••")

    def _add_edit_row(self, key: str, val: str, before_btn: Optional[QWidget] = None) -> None:
        w = QWidget()
        use_multi = self._allow_multiline and ("\n" in val or len(val) > 80)
        if use_multi:
            vl_wrap = QVBoxLayout(w)
            vl_wrap.setContentsMargins(0, 0, 0, 0)
            vl_wrap.setSpacing(3)
            top = QHBoxLayout()
            ke = QLineEdit(key)
            ke.setPlaceholderText("key")
            rm = QPushButton("×")
            rm.setObjectName("GhostButton")
            rm.setFixedSize(22, 22)
            rm.setToolTip("Remove")
            top.addWidget(ke, 1)
            top.addWidget(rm, 0)
            ve: QWidget = QPlainTextEdit(val)
            ve.setFixedHeight(76)
            vl_wrap.addLayout(top)
            vl_wrap.addWidget(ve)
        else:
            hl = QHBoxLayout(w)
            hl.setContentsMargins(0, 0, 0, 0)
            hl.setSpacing(5)
            ke = QLineEdit(key)
            ke.setPlaceholderText("key")
            ke.setMaximumWidth(165)
            ve = QLineEdit(val)
            ve.setPlaceholderText("value")
            rm = QPushButton("×")
            rm.setObjectName("GhostButton")
            rm.setFixedSize(22, 22)
            rm.setToolTip("Remove")
            hl.addWidget(ke, 0)
            hl.addWidget(ve, 1)
            hl.addWidget(rm, 0)

        entry = (ke, ve, w)
        self._rows.append(entry)

        def _remove():
            if entry in self._rows:
                self._rows.remove(entry)
            w.setParent(None)
            w.deleteLater()

        rm.clicked.connect(_remove)
        if before_btn is not None:
            idx = self._layout.indexOf(before_btn)
            self._layout.insertWidget(max(0, idx), w)
        else:
            self._layout.addWidget(w)

    def get_dict(self) -> Dict[str, str]:
        out: Dict[str, str] = {}
        for ke, ve, _w in self._rows:
            k = ke.text().strip()
            if not k:
                continue
            if isinstance(ve, QPlainTextEdit):
                out[k] = ve.toPlainText()
            else:
                out[k] = ve.text()
        return out


class _ServicePortsEditor(QWidget):
    """Editable list of Kubernetes Service ports (name, port, targetPort, protocol, nodePort)."""

    def __init__(self, ports: List[dict], parent=None) -> None:
        super().__init__(parent)
        self._rows: List[Tuple[QLineEdit, QLineEdit, QLineEdit, QComboBox, QLineEdit, QWidget]] = []
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(6)

        for p in ports:
            self._add_row(p)
        add_btn = QPushButton("+ Add port")
        add_btn.setObjectName("GhostButton")
        add_btn.clicked.connect(lambda: self._add_row({}, before_btn=add_btn))
        self._layout.addWidget(add_btn, 0, Qt.AlignmentFlag.AlignLeft)

    def _add_row(self, p: dict, before_btn: Optional[QWidget] = None) -> None:
        box = QFrame()
        box.setObjectName("SidebarKVRow")
        g = QGridLayout(box)
        g.setContentsMargins(6, 5, 6, 5)
        g.setHorizontalSpacing(5)
        g.setVerticalSpacing(4)

        name_e = QLineEdit(str(p.get("name") or ""))
        name_e.setPlaceholderText("name")
        port_e = QLineEdit(str(p.get("port") or ""))
        port_e.setPlaceholderText("port")
        tgt_e = QLineEdit(str(p.get("targetPort") or ""))
        tgt_e.setPlaceholderText("target")
        proto_c = QComboBox()
        proto_c.addItems(["TCP", "UDP", "SCTP"])
        proto_c.setCurrentText(str(p.get("protocol") or "TCP"))
        np_e = QLineEdit(str(p.get("nodePort") or ""))
        np_e.setPlaceholderText("nodePort")
        rm = QPushButton("×")
        rm.setObjectName("GhostButton")
        rm.setFixedSize(22, 22)

        g.addWidget(name_e, 0, 0)
        g.addWidget(port_e, 0, 1)
        g.addWidget(tgt_e, 0, 2)
        g.addWidget(rm, 0, 3)
        g.addWidget(proto_c, 1, 0)
        g.addWidget(np_e, 1, 1, 1, 2)

        entry = (name_e, port_e, tgt_e, proto_c, np_e, box)
        self._rows.append(entry)

        def _remove():
            if entry in self._rows:
                self._rows.remove(entry)
            box.setParent(None)
            box.deleteLater()

        rm.clicked.connect(_remove)
        if before_btn is not None:
            idx = self._layout.indexOf(before_btn)
            self._layout.insertWidget(max(0, idx), box)
        else:
            self._layout.addWidget(box)

    def get_ports(self) -> List[dict]:
        out: List[dict] = []
        for name_e, port_e, tgt_e, proto_c, np_e, _w in self._rows:
            if not port_e.text().strip():
                continue
            item: dict = {
                "port": _try_int(port_e.text()),
                "protocol": proto_c.currentText(),
            }
            if name_e.text().strip():
                item["name"] = name_e.text().strip()
            if tgt_e.text().strip():
                item["targetPort"] = _try_int(tgt_e.text())
            if np_e.text().strip():
                item["nodePort"] = _try_int(np_e.text())
            out.append(item)
        return out


class _ContainerPortsEditor(QWidget):
    """Editable list of Container ports (name, containerPort, protocol)."""

    def __init__(self, ports: List[dict], parent=None) -> None:
        super().__init__(parent)
        self._rows: List[Tuple[QLineEdit, QLineEdit, QComboBox, QWidget]] = []
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(4)

        for p in ports:
            self._add_row(p)
        add_btn = QPushButton("+ Add port")
        add_btn.setObjectName("GhostButton")
        add_btn.clicked.connect(lambda: self._add_row({}, before_btn=add_btn))
        self._layout.addWidget(add_btn, 0, Qt.AlignmentFlag.AlignLeft)

    def _add_row(self, p: dict, before_btn: Optional[QWidget] = None) -> None:
        w = QWidget()
        hl = QHBoxLayout(w)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(5)
        name_e = QLineEdit(str(p.get("name") or ""))
        name_e.setPlaceholderText("name")
        port_e = QLineEdit(str(p.get("containerPort") or ""))
        port_e.setPlaceholderText("port")
        port_e.setMaximumWidth(75)
        proto_c = QComboBox()
        proto_c.addItems(["TCP", "UDP", "SCTP"])
        proto_c.setCurrentText(str(p.get("protocol") or "TCP"))
        rm = QPushButton("×")
        rm.setObjectName("GhostButton")
        rm.setFixedSize(22, 22)
        hl.addWidget(port_e, 0)
        hl.addWidget(proto_c, 0)
        hl.addWidget(name_e, 1)
        hl.addWidget(rm, 0)

        entry = (name_e, port_e, proto_c, w)
        self._rows.append(entry)

        def _remove():
            if entry in self._rows:
                self._rows.remove(entry)
            w.setParent(None)
            w.deleteLater()

        rm.clicked.connect(_remove)
        if before_btn is not None:
            idx = self._layout.indexOf(before_btn)
            self._layout.insertWidget(max(0, idx), w)
        else:
            self._layout.addWidget(w)

    def get_ports(self) -> List[dict]:
        out: List[dict] = []
        for name_e, port_e, proto_c, _w in self._rows:
            if not port_e.text().strip():
                continue
            item: dict = {
                "containerPort": _try_int(port_e.text()),
                "protocol": proto_c.currentText(),
            }
            if name_e.text().strip():
                item["name"] = name_e.text().strip()
            out.append(item)
        return out


class ResourceSidebar(QFrame):
    """Right-hand structured inspector sidebar with compact icon header and rich Edit mode."""

    close_requested = Signal()
    refresh_requested = Signal()
    raw_yaml_requested = Signal(str, str, str)  # (spec_key, name, namespace)
    logs_requested = Signal(str, str, str)  # (spec_key, name, namespace)
    console_requested = Signal(str, str, str)  # (spec_key, name, namespace)
    delete_requested = Signal(str, str, str)  # (spec_key, name, namespace)
    save_requested = Signal(str)  # yaml_text

    def __init__(self, theme: str = "light", parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("ResourceSidebar")
        self.setMinimumWidth(520)
        self._theme = theme
        self._spec_key = ""
        self._name = ""
        self._namespace = ""
        self._obj: Optional[dict] = None
        self._events: List[dict] = []
        self._services: List[dict] = []
        self._editing = False
        self._collectors: List[Callable[[dict], None]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Compact 2-Row Header ──
        header = QFrame()
        header.setObjectName("SidebarHeader")
        hl = QVBoxLayout(header)
        hl.setContentsMargins(12, 9, 10, 9)
        hl.setSpacing(3)

        top_row = QHBoxLayout()
        top_row.setSpacing(6)
        self.kind_badge = QLabel("POD")
        self.kind_badge.setObjectName("KindPill")
        top_row.addWidget(self.kind_badge, 0)

        self.name_label = QLabel("")
        self.name_label.setObjectName("SidebarTitle")
        self.name_label.setStyleSheet("font-size: 13.5px; font-weight: 700;")
        self.name_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        top_row.addWidget(self.name_label, 1)

        self.logs_btn = QPushButton()
        self.logs_btn.setObjectName("GhostButton")
        self.logs_btn.setFixedSize(26, 26)
        self.logs_btn.setIconSize(QSize(13, 13))
        self.logs_btn.setToolTip("Show Logs")
        self.logs_btn.clicked.connect(
            lambda: self.logs_requested.emit(self._spec_key, self._name, self._namespace)
        )
        top_row.addWidget(self.logs_btn, 0)

        self.ssh_btn = QPushButton()
        self.ssh_btn.setObjectName("GhostButton")
        self.ssh_btn.setFixedSize(26, 26)
        self.ssh_btn.setIconSize(QSize(13, 13))
        self.ssh_btn.setToolTip("Open Pod Shell / Console")
        self.ssh_btn.clicked.connect(
            lambda: self.console_requested.emit(self._spec_key, self._name, self._namespace)
        )
        top_row.addWidget(self.ssh_btn, 0)

        self.edit_btn = QPushButton()
        self.edit_btn.setObjectName("EditToggleBtn")
        self.edit_btn.setCheckable(True)
        self.edit_btn.setFixedSize(26, 26)
        self.edit_btn.setIconSize(QSize(13, 13))
        self.edit_btn.setToolTip("Toggle Edit Mode")
        self.edit_btn.setStyleSheet("padding: 0px;")
        self.edit_btn.clicked.connect(self._on_edit_toggled)
        top_row.addWidget(self.edit_btn, 0)

        self.raw_btn = QPushButton()
        self.raw_btn.setObjectName("GhostButton")
        self.raw_btn.setFixedSize(26, 26)
        self.raw_btn.setIconSize(QSize(13, 13))
        self.raw_btn.setToolTip("Open Raw YAML Editor")
        self.raw_btn.clicked.connect(
            lambda: self.raw_yaml_requested.emit(self._spec_key, self._name, self._namespace)
        )
        top_row.addWidget(self.raw_btn, 0)

        self.delete_btn = QPushButton()
        self.delete_btn.setObjectName("GhostButton")
        self.delete_btn.setFixedSize(26, 26)
        self.delete_btn.setIconSize(QSize(13, 13))
        self.delete_btn.setToolTip("Delete resource (asks for confirmation)")
        self.delete_btn.clicked.connect(
            lambda: self.delete_requested.emit(self._spec_key, self._name, self._namespace)
        )
        top_row.addWidget(self.delete_btn, 0)

        self.refresh_btn = QPushButton()
        self.refresh_btn.setObjectName("GhostButton")
        self.refresh_btn.setFixedSize(26, 26)
        self.refresh_btn.setIconSize(QSize(13, 13))
        self.refresh_btn.setToolTip("Refresh details")
        self.refresh_btn.clicked.connect(self.refresh_requested.emit)
        top_row.addWidget(self.refresh_btn, 0)

        self.close_btn = QPushButton()
        self.close_btn.setObjectName("GhostButton")
        self.close_btn.setFixedSize(26, 26)
        self.close_btn.setIconSize(QSize(13, 13))
        self.close_btn.setToolTip("Close inspector")
        self.close_btn.clicked.connect(self.close_requested.emit)
        top_row.addWidget(self.close_btn, 0)
        hl.addLayout(top_row)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(8)
        self.ns_label = QLabel("")
        self.ns_label.setObjectName("Muted")
        self.ns_label.setStyleSheet("font-size: 11px;")
        meta_row.addWidget(self.ns_label)
        self.status_badge = QLabel("")
        meta_row.addWidget(self.status_badge)
        meta_row.addStretch()
        hl.addLayout(meta_row)

        root.addWidget(header)
        self._apply_header_icons()

        # ── Sleek Indeterminate Loading Bar ──
        self.loading_bar = QProgressBar()
        self.loading_bar.setObjectName("ThinLoader")
        self.loading_bar.setRange(0, 0)
        self.loading_bar.setTextVisible(False)
        self.loading_bar.setFixedHeight(3)
        self.loading_bar.setVisible(False)
        root.addWidget(self.loading_bar)

        # ── Sticky Edit Action Bar ──
        self.edit_bar = QFrame()
        self.edit_bar.setObjectName("SidebarEditBar")
        ebl = QHBoxLayout(self.edit_bar)
        ebl.setContentsMargins(12, 6, 12, 6)
        ebl.setSpacing(6)
        eb_lbl = QLabel("Editing")
        eb_lbl.setStyleSheet("font-size: 11px; font-weight: 700;")
        ebl.addWidget(eb_lbl)
        ebl.addStretch()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setObjectName("GhostButton")
        cancel_btn.clicked.connect(self._cancel_edit)
        ebl.addWidget(cancel_btn)
        save_btn = QPushButton("Save Changes")
        save_btn.setObjectName("PrimaryButton")
        save_btn.clicked.connect(self._save_changes)
        ebl.addWidget(save_btn)
        self.edit_bar.setVisible(False)
        root.addWidget(self.edit_bar)

        # ── Scrollable Body ──
        self.scroll = QScrollArea()
        self.scroll.setObjectName("SidebarScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.body_host = QWidget()
        self.body_host.setObjectName("SidebarBody")
        self.body_layout = QVBoxLayout(self.body_host)
        self.body_layout.setContentsMargins(12, 12, 12, 20)
        self.body_layout.setSpacing(10)
        self.scroll.setWidget(self.body_host)
        root.addWidget(self.scroll, 1)

    def _apply_header_icons(self) -> None:
        ic = "#64748B" if self._theme == "light" else "#94A3B8"
        del_ic = "#DC2626" if self._theme == "light" else "#F87171"
        edit_ic = "#FFFFFF" if self._editing else ic
        self.logs_btn.setIcon(icons.icon("logs", ic, 13))
        self.ssh_btn.setIcon(icons.icon("terminal", ic, 13))
        self.edit_btn.setIcon(icons.icon("edit", edit_ic, 13))
        self.raw_btn.setIcon(icons.icon("code", ic, 13))
        self.delete_btn.setIcon(icons.icon("trash", del_ic, 13))
        self.refresh_btn.setIcon(icons.icon("refresh", ic, 13))
        self.close_btn.setIcon(icons.icon("close", ic, 13))

    def _update_action_visibility(self, spec_key: str) -> None:
        self.logs_btn.setVisible(spec_key in ("pods", "deployments", "statefulsets", "daemonsets"))
        self.ssh_btn.setVisible(spec_key == "pods")
        self.delete_btn.setVisible(spec_key != "events")

    def set_theme(self, theme: str) -> None:
        self._theme = theme
        self._apply_header_icons()
        if self._obj is not None:
            self._render()

    def set_loading(self, spec_key: str, name: str, namespace: str) -> None:
        self._spec_key = spec_key
        self._name = name
        self._namespace = namespace
        self._obj = None
        self._events = []
        self._services = []
        self._editing = False
        self.edit_btn.setChecked(False)
        self.edit_btn.setEnabled(False)
        self.edit_bar.setVisible(False)
        self.loading_bar.setVisible(True)
        self._update_action_visibility(spec_key)
        self._apply_header_icons()

        self.kind_badge.setText(spec_key.rstrip("s").upper())
        self.name_label.setText(name)
        self.ns_label.setText(namespace if namespace else "cluster-scoped")
        self.status_badge.setVisible(False)
        self._clear_body()
        lbl = QLabel(f"Loading {name}…")
        lbl.setObjectName("Muted")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setContentsMargins(0, 36, 0, 0)
        self.body_layout.addWidget(lbl)
        self.body_layout.addStretch()

    def set_error(self, message: str) -> None:
        self.loading_bar.setVisible(False)
        self._clear_body()
        self.edit_btn.setEnabled(False)
        lbl = QLabel(f"Could not load details:\n{message}")
        lbl.setObjectName("Muted")
        lbl.setWordWrap(True)
        lbl.setContentsMargins(4, 16, 4, 0)
        self.body_layout.addWidget(lbl)
        self.body_layout.addStretch()

    def set_details(
        self,
        spec_key: str,
        name: str,
        namespace: str,
        obj: dict,
        events: List[dict],
        services: List[dict],
        still_loading_extras: bool = False,
    ) -> None:
        self._spec_key = spec_key
        self._name = name
        self._namespace = namespace
        self._obj = obj
        self._events = events or []
        self._services = services or []
        self._editing = False
        self.edit_btn.setChecked(False)
        self.edit_btn.setEnabled(True)
        self.edit_bar.setVisible(False)
        self.loading_bar.setVisible(still_loading_extras)
        self._update_action_visibility(spec_key)
        self._apply_header_icons()
        self._render()

    def update_enrichment(self, events: List[dict], services: List[dict]) -> None:
        """Merge background-loaded events & matching services without discarding unsaved edits."""
        self._events = events or []
        self._services = services or []
        self.loading_bar.setVisible(False)
        if self._obj is not None and not self._editing:
            self._render()

    def _on_edit_toggled(self, checked: bool) -> None:
        if self._obj is None:
            self.edit_btn.setChecked(False)
            return
        self._editing = checked
        self.edit_bar.setVisible(checked)
        self._apply_header_icons()
        self._render()

    def _cancel_edit(self) -> None:
        self._editing = False
        self.edit_btn.setChecked(False)
        self.edit_bar.setVisible(False)
        self._update_action_visibility(spec_key)
        self._apply_header_icons()
        self._render()

    def _save_changes(self) -> None:
        if self._obj is None:
            return
        updated = _clean_for_apply(self._obj)
        for fn in self._collectors:
            fn(updated)
        yaml_text = yaml.safe_dump(updated, sort_keys=False)
        self._editing = False
        self.edit_btn.setChecked(False)
        self.edit_bar.setVisible(False)
        self._apply_header_icons()
        self.save_requested.emit(yaml_text)

    def _clear_body(self) -> None:
        self._collectors.clear()
        while self.body_layout.count():
            item = self.body_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _make_card(self, title: str, badge: str = "") -> Tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("SidebarCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(13, 10, 13, 11)
        cl.setSpacing(8)
        hdr = QHBoxLayout()
        tl = QLabel(title)
        tl.setObjectName("SidebarCardTitle")
        hdr.addWidget(tl)
        if badge:
            bl = QLabel(badge)
            bl.setObjectName("CountPill")
            hdr.addWidget(bl)
        hdr.addStretch()
        cl.addLayout(hdr)
        return card, cl

    def _add_kv_grid(self, parent_layout: QVBoxLayout, rows: List[Tuple[str, str]]) -> None:
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(5)
        for r, (k, v) in enumerate(rows):
            kl = QLabel(k)
            kl.setObjectName("SidebarKey")
            vl = QLabel(str(v) if v not in (None, "") else "—")
            vl.setObjectName("SidebarVal")
            vl.setWordWrap(True)
            vl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            grid.addWidget(kl, r, 0, Qt.AlignmentFlag.AlignTop)
            grid.addWidget(vl, r, 1, Qt.AlignmentFlag.AlignTop)
        grid.setColumnStretch(1, 1)
        parent_layout.addLayout(grid)

    def _render(self) -> None:
        if self._obj is None:
            return
        self._clear_body()
        obj = self._obj
        meta = obj.get("metadata") or {}
        spec = obj.get("spec") or {}
        status = obj.get("status") or {}

        kind_text = str(obj.get("kind") or self._spec_key.rstrip("s")).upper()
        self.kind_badge.setText(kind_text)
        self.name_label.setText(meta.get("name") or self._name)
        ns = meta.get("namespace") or self._namespace
        self.ns_label.setText(ns if ns else "cluster-scoped")

        st_label, st_tone = _status_summary(self._spec_key, obj)
        bg, brd, fg = _tone_colors(st_tone, self._theme)
        self.status_badge.setText(f"● {st_label}")
        self.status_badge.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border: 1px solid {brd}; "
            "border-radius: 9px; padding: 1px 7px; font-size: 10.5px; font-weight: 600;"
        )
        self.status_badge.setVisible(True)

        self._render_overview(meta, spec, status)

        pod_spec = _get_pod_template_spec(self._spec_key, obj)
        if pod_spec is not None:
            self._render_resources_card(pod_spec)
            self._render_containers_card(pod_spec, status)
            self._render_services_card()
            self._render_scheduling_card(pod_spec)
        elif self._spec_key == "services":
            self._render_service_spec_card(spec, status)
        elif self._spec_key == "ingresses":
            self._render_ingress_card(spec)
        elif self._spec_key == "nodes":
            self._render_node_resources_card(status)
        elif self._spec_key == "configmaps":
            self._render_data_card("Data", obj.get("data") or {}, masked=False)
        elif self._spec_key == "secrets":
            decoded = {}
            for k, v in (obj.get("data") or {}).items():
                try:
                    decoded[k] = base64.b64decode(v).decode("utf-8", errors="replace")
                except Exception:
                    decoded[k] = str(v)
            self._render_data_card("Data", decoded, masked=True, is_secret=True)

        self._render_meta_kv_card("Labels", meta.get("labels") or {}, "labels")
        self._render_meta_kv_card("Annotations", meta.get("annotations") or {}, "annotations")

        conditions = status.get("conditions") or []
        if conditions:
            self._render_conditions_card(conditions)

        self._render_events_card()
        self.body_layout.addStretch()

    def _render_overview(self, meta: dict, spec: dict, status: dict) -> None:
        card, cl = self._make_card("Overview")
        rows: List[Tuple[str, str]] = [("Age", _format_age(meta.get("creationTimestamp")))]
        if self._spec_key == "pods":
            rows += [
                ("Node", spec.get("nodeName") or "Unscheduled"),
                ("Pod IP", status.get("podIP") or "—"),
                ("Host IP", status.get("hostIP") or "—"),
                ("QoS Class", status.get("qosClass") or "—"),
                ("Restart Policy", spec.get("restartPolicy") or "Always"),
                ("Service Account", spec.get("serviceAccountName") or "default"),
            ]
        elif self._spec_key in ("deployments", "statefulsets"):
            desired = int(spec.get("replicas") or 0)
            ready = int(status.get("readyReplicas") or 0)
            avail = int(status.get("availableReplicas") or 0)
            if self._editing:
                rep_row = QHBoxLayout()
                rl = QLabel("Replicas")
                rl.setObjectName("SidebarKey")
                spin = QSpinBox()
                spin.setRange(0, 500)
                spin.setValue(desired)
                rep_row.addWidget(rl)
                rep_row.addStretch()
                rep_row.addWidget(spin)
                cl.addLayout(rep_row)
                self._collectors.append(
                    lambda upd, s=spin: upd.setdefault("spec", {}).__setitem__("replicas", s.value())
                )

                strat_key = "strategy" if self._spec_key == "deployments" else "updateStrategy"
                cur_strat = str((spec.get(strat_key) or {}).get("type") or "RollingUpdate")
                sc = QComboBox()
                sc.addItems(
                    ["RollingUpdate", "Recreate"]
                    if self._spec_key == "deployments"
                    else ["RollingUpdate", "OnDelete"]
                )
                sc.setCurrentText(cur_strat)
                sr = QHBoxLayout()
                sl = QLabel("Strategy")
                sl.setObjectName("SidebarKey")
                sr.addWidget(sl)
                sr.addStretch()
                sr.addWidget(sc)
                cl.addLayout(sr)
                self._collectors.append(
                    lambda upd, sk=strat_key, c=sc: upd.setdefault("spec", {})
                    .setdefault(sk, {})
                    .__setitem__("type", c.currentText())
                )
            else:
                rows.append(("Replicas", f"{ready} ready / {desired} desired ({avail} available)"))
                strategy = (spec.get("strategy") or spec.get("updateStrategy") or {}).get("type")
                if strategy:
                    rows.append(("Strategy", strategy))
        elif self._spec_key == "daemonsets":
            rows += [
                ("Desired", str(status.get("desiredNumberScheduled") or 0)),
                ("Ready", str(status.get("numberReady") or 0)),
                ("Available", str(status.get("numberAvailable") or 0)),
            ]
        elif self._spec_key == "nodes":
            info = status.get("nodeInfo") or {}
            rows += [
                ("OS / Arch", f"{info.get('osImage', '—')} ({info.get('architecture', '—')})"),
                ("Kubelet", info.get("kubeletVersion") or "—"),
                ("Runtime", info.get("containerRuntimeVersion") or "—"),
            ]
        uid = meta.get("uid") or ""
        if uid:
            rows.append(("UID", uid[:18] + ("…" if len(uid) > 18 else "")))
        self._add_kv_grid(cl, rows)

        if self._editing and self._spec_key == "pods":
            hint = QLabel(
                "Pod runtime spec is immutable in Kubernetes. You can edit Labels & Annotations "
                "below, or click </> for raw YAML."
            )
            hint.setObjectName("Muted")
            hint.setWordWrap(True)
            hint.setStyleSheet("font-size: 11px; margin-top: 2px;")
            cl.addWidget(hint)
        self.body_layout.addWidget(card)

    def _render_scheduling_card(self, pod_spec: dict) -> None:
        can_edit = self._editing and self._spec_key in ("deployments", "statefulsets", "daemonsets")
        node_sel = pod_spec.get("nodeSelector") or {}
        sa = pod_spec.get("serviceAccountName") or ""
        if not can_edit and not node_sel and not sa:
            return
        card, cl = self._make_card("Scheduling & Access")
        if can_edit:
            sa_row = QHBoxLayout()
            sl = QLabel("ServiceAccount")
            sl.setObjectName("SidebarKey")
            sa_edit = QLineEdit(str(sa))
            sa_edit.setPlaceholderText("default")
            sa_row.addWidget(sl)
            sa_row.addWidget(sa_edit, 1)
            cl.addLayout(sa_row)

            def _apply_sa(upd, se=sa_edit):
                tps = upd.setdefault("spec", {}).setdefault("template", {}).setdefault("spec", {})
                if se.text().strip():
                    tps["serviceAccountName"] = se.text().strip()
                else:
                    tps.pop("serviceAccountName", None)
            self._collectors.append(_apply_sa)

            nsl = QLabel("Node Selector")
            nsl.setObjectName("SidebarKey")
            cl.addWidget(nsl)
            ns_ed = _KVEditor(dict(node_sel), editing=True)
            cl.addWidget(ns_ed)

            def _apply_ns(upd, ed=ns_ed):
                tps = upd.setdefault("spec", {}).setdefault("template", {}).setdefault("spec", {})
                d = ed.get_dict()
                if d:
                    tps["nodeSelector"] = d
                else:
                    tps.pop("nodeSelector", None)
            self._collectors.append(_apply_ns)
        else:
            rows = []
            if sa:
                rows.append(("ServiceAccount", sa))
            if node_sel:
                rows.append(("Node Selector", ", ".join(f"{k}={v}" for k, v in node_sel.items())))
            self._add_kv_grid(cl, rows)
        self.body_layout.addWidget(card)

    def _render_resources_card(self, pod_spec: dict) -> None:
        containers = pod_spec.get("containers") or []
        if not containers:
            return
        can_edit_spec = self._editing and self._spec_key in (
            "deployments",
            "statefulsets",
            "daemonsets",
        )
        card, cl = self._make_card("CPU & Memory")
        for idx, c in enumerate(containers):
            res = c.get("resources") or {}
            req = res.get("requests") or {}
            lim = res.get("limits") or {}

            cname = QLabel(str(c.get("name") or f"container-{idx}"))
            cname.setStyleSheet("font-weight: 600; font-size: 12px;")
            cl.addWidget(cname)

            if can_edit_spec:
                g = QGridLayout()
                g.setHorizontalSpacing(6)
                g.setVerticalSpacing(5)
                cpu_req = QLineEdit(str(req.get("cpu") or ""))
                cpu_req.setPlaceholderText("100m")
                cpu_lim = QLineEdit(str(lim.get("cpu") or ""))
                cpu_lim.setPlaceholderText("500m")
                mem_req = QLineEdit(str(req.get("memory") or ""))
                mem_req.setPlaceholderText("128Mi")
                mem_lim = QLineEdit(str(lim.get("memory") or ""))
                mem_lim.setPlaceholderText("512Mi")

                for col_i, txt in enumerate(("Metric", "Request", "Limit")):
                    hl = QLabel(txt)
                    hl.setObjectName("SidebarKey")
                    g.addWidget(hl, 0, col_i)
                g.addWidget(QLabel("CPU"), 1, 0)
                g.addWidget(cpu_req, 1, 1)
                g.addWidget(cpu_lim, 1, 2)
                g.addWidget(QLabel("Memory"), 2, 0)
                g.addWidget(mem_req, 2, 1)
                g.addWidget(mem_lim, 2, 2)
                cl.addLayout(g)

                def _apply_res(upd, i=idx, cr=cpu_req, clm=cpu_lim, mr=mem_req, mlm=mem_lim):
                    conts = (
                        upd.setdefault("spec", {})
                        .setdefault("template", {})
                        .setdefault("spec", {})
                        .setdefault("containers", [])
                    )
                    if i >= len(conts):
                        return
                    r_obj = conts[i].setdefault("resources", {})
                    reqs, lims = {}, {}
                    if cr.text().strip():
                        reqs["cpu"] = cr.text().strip()
                    if mr.text().strip():
                        reqs["memory"] = mr.text().strip()
                    if clm.text().strip():
                        lims["cpu"] = clm.text().strip()
                    if mlm.text().strip():
                        lims["memory"] = mlm.text().strip()
                    if reqs:
                        r_obj["requests"] = reqs
                    else:
                        r_obj.pop("requests", None)
                    if lims:
                        r_obj["limits"] = lims
                    else:
                        r_obj.pop("limits", None)

                self._collectors.append(_apply_res)
            else:
                self._add_kv_grid(
                    cl,
                    [
                        ("CPU Req / Lim", f"{req.get('cpu', '—')}  /  {lim.get('cpu', '—')}"),
                        ("Mem Req / Lim", f"{req.get('memory', '—')}  /  {lim.get('memory', '—')}"),
                    ],
                )
        self.body_layout.addWidget(card)

    def _render_node_resources_card(self, status: dict) -> None:
        cap = status.get("capacity") or {}
        alloc = status.get("allocatable") or {}
        card, cl = self._make_card("Capacity & Allocatable")
        self._add_kv_grid(
            cl,
            [
                ("CPU", f"{alloc.get('cpu', '—')} alloc  /  {cap.get('cpu', '—')} cap"),
                ("Memory", f"{alloc.get('memory', '—')} alloc  /  {cap.get('memory', '—')} cap"),
                ("Pods", f"{alloc.get('pods', '—')} alloc  /  {cap.get('pods', '—')} cap"),
                ("Storage", f"{alloc.get('ephemeral-storage', '—')}"),
            ],
        )
        self.body_layout.addWidget(card)

    def _render_containers_card(self, pod_spec: dict, status: dict) -> None:
        containers = pod_spec.get("containers") or []
        if not containers:
            return
        can_edit_spec = self._editing and self._spec_key in (
            "deployments",
            "statefulsets",
            "daemonsets",
        )
        cstatus_map = {cs.get("name"): cs for cs in (status.get("containerStatuses") or [])}
        card, cl = self._make_card("Containers", str(len(containers)))

        for idx, c in enumerate(containers):
            box = QFrame()
            box.setObjectName("SidebarKVRow")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(9, 8, 9, 8)
            bl.setSpacing(6)

            name = str(c.get("name") or f"container-{idx}")
            cs = cstatus_map.get(name) or {}
            head = QHBoxLayout()
            nl = QLabel(name)
            nl.setStyleSheet("font-weight: 700; font-size: 12px;")
            head.addWidget(nl)
            head.addStretch()
            if cs:
                ready = bool(cs.get("ready"))
                restarts = int(cs.get("restartCount") or 0)
                sl = QLabel(f"{'Ready' if ready else 'Not Ready'} · {restarts} restarts")
                sl.setStyleSheet(
                    f"font-size: 11px; font-weight: 600; color: {'#047857' if ready else '#B45309'};"
                    if self._theme == "light"
                    else f"font-size: 11px; font-weight: 600; color: {'#4ADE80' if ready else '#FBBF24'};"
                )
                head.addWidget(sl)
            bl.addLayout(head)

            if can_edit_spec:
                img_lbl = QLabel("Image")
                img_lbl.setObjectName("SidebarKey")
                img_edit = QLineEdit(str(c.get("image") or ""))
                bl.addWidget(img_lbl)
                bl.addWidget(img_edit)

                pp_row = QHBoxLayout()
                pp_lbl = QLabel("Pull Policy")
                pp_lbl.setObjectName("SidebarKey")
                pp_combo = QComboBox()
                pp_combo.addItems(["IfNotPresent", "Always", "Never"])
                pp_combo.setCurrentText(str(c.get("imagePullPolicy") or "IfNotPresent"))
                pp_row.addWidget(pp_lbl)
                pp_row.addStretch()
                pp_row.addWidget(pp_combo)
                bl.addLayout(pp_row)

                cmd_lbl = QLabel("Command")
                cmd_lbl.setObjectName("SidebarKey")
                cmd_edit = QLineEdit(_format_cmd_line(c.get("command")))
                cmd_edit.setPlaceholderText("Optional entrypoint command")
                bl.addWidget(cmd_lbl)
                bl.addWidget(cmd_edit)

                args_lbl = QLabel("Args")
                args_lbl.setObjectName("SidebarKey")
                args_edit = QLineEdit(_format_cmd_line(c.get("args")))
                args_edit.setPlaceholderText("Optional arguments")
                bl.addWidget(args_lbl)
                bl.addWidget(args_edit)

                ports_lbl = QLabel("Ports")
                ports_lbl.setObjectName("SidebarKey")
                bl.addWidget(ports_lbl)
                ports_ed = _ContainerPortsEditor(c.get("ports") or [])
                bl.addWidget(ports_ed)

                def _apply_container(
                    upd,
                    i=idx,
                    ie=img_edit,
                    ppc=pp_combo,
                    ce=cmd_edit,
                    ae=args_edit,
                    pe=ports_ed,
                ):
                    conts = (
                        upd.setdefault("spec", {})
                        .setdefault("template", {})
                        .setdefault("spec", {})
                        .setdefault("containers", [])
                    )
                    if i >= len(conts):
                        return
                    if ie.text().strip():
                        conts[i]["image"] = ie.text().strip()
                    conts[i]["imagePullPolicy"] = ppc.currentText()
                    cmd = _parse_cmd_line(ce.text())
                    if cmd:
                        conts[i]["command"] = cmd
                    else:
                        conts[i].pop("command", None)
                    args = _parse_cmd_line(ae.text())
                    if args:
                        conts[i]["args"] = args
                    else:
                        conts[i].pop("args", None)
                    new_ports = pe.get_ports()
                    if new_ports:
                        conts[i]["ports"] = new_ports
                    else:
                        conts[i].pop("ports", None)

                self._collectors.append(_apply_container)
            else:
                kv_rows = [
                    ("Image", str(c.get("image") or "—")),
                    ("Pull Policy", str(c.get("imagePullPolicy") or "IfNotPresent")),
                ]
                if c.get("command"):
                    kv_rows.append(("Command", _format_cmd_line(c.get("command"))))
                if c.get("args"):
                    kv_rows.append(("Args", _format_cmd_line(c.get("args"))))
                ports = c.get("ports") or []
                if ports:
                    p_str = ", ".join(
                        f"{p.get('containerPort')}/{p.get('protocol', 'TCP')}"
                        + (f" ({p.get('name')})" if p.get("name") else "")
                        for p in ports
                    )
                    kv_rows.append(("Ports", p_str))
                self._add_kv_grid(bl, kv_rows)

            env_list = c.get("env") or []
            plain_env = {str(e.get("name")): str(e.get("value", "")) for e in env_list if "value" in e}
            if plain_env or can_edit_spec:
                el = QLabel("Environment")
                el.setObjectName("SidebarKey")
                bl.addWidget(el)
                env_ed = _KVEditor(plain_env, editing=can_edit_spec)
                bl.addWidget(env_ed)
                if can_edit_spec:
                    def _apply_env(upd, i=idx, ed=env_ed):
                        conts = (
                            upd.setdefault("spec", {})
                            .setdefault("template", {})
                            .setdefault("spec", {})
                            .setdefault("containers", [])
                        )
                        if i >= len(conts):
                            return
                        existing_ref_envs = [e for e in (conts[i].get("env") or []) if "value" not in e]
                        new_plain = [{"name": k, "value": v} for k, v in ed.get_dict().items()]
                        merged = new_plain + existing_ref_envs
                        if merged:
                            conts[i]["env"] = merged
                        else:
                            conts[i].pop("env", None)

                    self._collectors.append(_apply_env)

            cl.addWidget(box)

        self.body_layout.addWidget(card)

    def _render_services_card(self) -> None:
        if not self._services:
            return
        card, cl = self._make_card("Services & Ports", str(len(self._services)))
        for svc in self._services:
            smeta = svc.get("metadata") or {}
            sspec = svc.get("spec") or {}
            ports = sspec.get("ports") or []
            p_str = ", ".join(
                f"{p.get('port')} → {p.get('targetPort')}/{p.get('protocol', 'TCP')}"
                + (f" (node:{p.get('nodePort')})" if p.get("nodePort") else "")
                for p in ports
            ) or "—"
            box = QFrame()
            box.setObjectName("SidebarKVRow")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(9, 7, 9, 7)
            bl.setSpacing(4)
            title = QLabel(f"{smeta.get('name', '—')}  ({sspec.get('type', 'ClusterIP')})")
            title.setStyleSheet("font-weight: 600; font-size: 12px;")
            bl.addWidget(title)
            self._add_kv_grid(bl, [("Cluster IP", sspec.get("clusterIP") or "—"), ("Ports", p_str)])
            cl.addWidget(box)
        self.body_layout.addWidget(card)

    def _render_service_spec_card(self, spec: dict, status: dict) -> None:
        card, cl = self._make_card("Service Networking")
        if self._editing:
            type_combo = QComboBox()
            type_combo.addItems(["ClusterIP", "NodePort", "LoadBalancer", "ExternalName"])
            type_combo.setCurrentText(str(spec.get("type") or "ClusterIP"))
            row = QHBoxLayout()
            row.addWidget(QLabel("Type"))
            row.addStretch()
            row.addWidget(type_combo)
            cl.addLayout(row)
            self._collectors.append(
                lambda upd, tc=type_combo: upd.setdefault("spec", {}).__setitem__("type", tc.currentText())
            )

            pl = QLabel("Ports")
            pl.setObjectName("SidebarKey")
            cl.addWidget(pl)
            ports_ed = _ServicePortsEditor(spec.get("ports") or [])
            cl.addWidget(ports_ed)
            self._collectors.append(
                lambda upd, pe=ports_ed: upd.setdefault("spec", {}).__setitem__("ports", pe.get_ports())
            )
        else:
            ports = spec.get("ports") or []
            p_str = ", ".join(
                f"{p.get('port')} → {p.get('targetPort')}/{p.get('protocol', 'TCP')}"
                + (f" (node:{p.get('nodePort')})" if p.get("nodePort") else "")
                for p in ports
            ) or "—"
            ing = ((status.get("loadBalancer") or {}).get("ingress") or [])
            ext = ", ".join(i.get("ip") or i.get("hostname") or "" for i in ing) or "—"
            self._add_kv_grid(
                cl,
                [
                    ("Cluster IP", spec.get("clusterIP") or "—"),
                    ("External", ext),
                    ("Ports", p_str),
                ],
            )
        sel = spec.get("selector") or {}
        if sel or self._editing:
            sl = QLabel("Selector")
            sl.setObjectName("SidebarKey")
            cl.addWidget(sl)
            sel_ed = _KVEditor(dict(sel), editing=self._editing)
            cl.addWidget(sel_ed)
            if self._editing:
                self._collectors.append(
                    lambda upd, ed=sel_ed: upd.setdefault("spec", {}).__setitem__("selector", ed.get_dict())
                )
        self.body_layout.addWidget(card)

    def _render_ingress_card(self, spec: dict) -> None:
        rules = spec.get("rules") or []
        card, cl = self._make_card("Ingress Rules", str(len(rules)))
        if self._editing:
            cls_row = QHBoxLayout()
            cl_lbl = QLabel("Class")
            cl_lbl.setObjectName("SidebarKey")
            cls_edit = QLineEdit(str(spec.get("ingressClassName") or ""))
            cls_edit.setPlaceholderText("e.g. nginx")
            cls_row.addWidget(cl_lbl)
            cls_row.addWidget(cls_edit, 1)
            cl.addLayout(cls_row)

            def _apply_cls(upd, ce=cls_edit):
                if ce.text().strip():
                    upd.setdefault("spec", {})["ingressClassName"] = ce.text().strip()
                else:
                    upd.setdefault("spec", {}).pop("ingressClassName", None)
            self._collectors.append(_apply_cls)

        for r_idx, rule in enumerate(rules):
            host = rule.get("host") or "*"
            paths = ((rule.get("http") or {}).get("paths") or [])
            if self._editing:
                h_edit = QLineEdit(str(rule.get("host") or ""))
                h_edit.setPlaceholderText("Host (e.g. app.example.com)")
                cl.addWidget(h_edit)

                def _apply_host(upd, ri=r_idx, he=h_edit):
                    rlist = upd.setdefault("spec", {}).setdefault("rules", [])
                    if ri < len(rlist):
                        if he.text().strip():
                            rlist[ri]["host"] = he.text().strip()
                        else:
                            rlist[ri].pop("host", None)
                self._collectors.append(_apply_host)
            else:
                p_lines = []
                for p in paths:
                    svc = ((p.get("backend") or {}).get("service") or {})
                    port = (svc.get("port") or {}).get("number") or (svc.get("port") or {}).get("name") or ""
                    p_lines.append(f"{p.get('path', '/')} → {svc.get('name', '—')}:{port}")
                self._add_kv_grid(cl, [(host, "\n".join(p_lines) or "—")])
        self.body_layout.addWidget(card)

    def _render_data_card(
        self,
        title: str,
        data: Dict[str, str],
        masked: bool = False,
        is_secret: bool = False,
    ) -> None:
        card, cl = self._make_card(title, str(len(data)))
        ed = _KVEditor(
            data,
            editing=self._editing,
            masked=(masked and not self._editing),
            allow_multiline=True,
        )
        cl.addWidget(ed)
        if self._editing:
            if is_secret:
                def _apply_secret(upd, editor=ed):
                    upd["data"] = {
                        k: base64.b64encode(v.encode("utf-8")).decode("ascii")
                        for k, v in editor.get_dict().items()
                    }
                    upd.pop("stringData", None)
                self._collectors.append(_apply_secret)
            else:
                self._collectors.append(lambda upd, editor=ed: upd.__setitem__("data", editor.get_dict()))
        self.body_layout.addWidget(card)

    def _render_meta_kv_card(self, title: str, data: dict, field_name: str) -> None:
        if not data and not self._editing:
            return
        card, cl = self._make_card(title, str(len(data)))
        ed = _KVEditor(dict(data), editing=self._editing)
        cl.addWidget(ed)
        if self._editing:
            self._collectors.append(
                lambda upd, fn=field_name, editor=ed: upd.setdefault("metadata", {}).__setitem__(
                    fn, editor.get_dict()
                )
            )
        self.body_layout.addWidget(card)

    def _render_conditions_card(self, conditions: List[dict]) -> None:
        card, cl = self._make_card("Conditions", str(len(conditions)))
        for cond in conditions:
            ctype = cond.get("type") or "Condition"
            cstatus = str(cond.get("status") or "Unknown")
            ok = cstatus == "True"
            dot_col = (
                ("#047857" if ok else "#B45309")
                if self._theme == "light"
                else ("#4ADE80" if ok else "#FBBF24")
            )
            msg = cond.get("message") or cond.get("reason") or ""
            lbl = QLabel(
                f"<span style='color:{dot_col};'>●</span>  <b>{ctype}</b>: {cstatus}"
                + (f" — {msg}" if msg else "")
            )
            lbl.setWordWrap(True)
            lbl.setStyleSheet("font-size: 11.5px;")
            cl.addWidget(lbl)
        self.body_layout.addWidget(card)

    def _render_events_card(self) -> None:
        card, cl = self._make_card("Events", str(len(self._events)))
        if not self._events:
            empty = QLabel("No recent events for this resource.")
            empty.setObjectName("Muted")
            cl.addWidget(empty)
            self.body_layout.addWidget(card)
            return

        for ev in self._events[:25]:
            ev_type = str(ev.get("type") or "Normal")
            is_warn = ev_type.lower() != "normal"
            reason = str(ev.get("reason") or "")
            msg = str(ev.get("message") or "")
            count = int(ev.get("count") or 1)
            ts = ev.get("lastTimestamp") or ev.get("eventTime") or (ev.get("metadata") or {}).get("creationTimestamp")
            age = _format_age(ts)

            box = QFrame()
            box.setObjectName("SidebarKVRow")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(9, 6, 9, 6)
            bl.setSpacing(2)

            top = QHBoxLayout()
            badge_col = (
                ("#B45309" if is_warn else "#0E7490")
                if self._theme == "light"
                else ("#FBBF24" if is_warn else "#22D3EE")
            )
            rl = QLabel(f"<span style='color:{badge_col};font-weight:700;'>{ev_type}</span> · <b>{reason}</b>")
            rl.setStyleSheet("font-size: 11px;")
            top.addWidget(rl)
            top.addStretch()
            meta_lbl = QLabel(f"×{count} · {age}" if count > 1 else age)
            meta_lbl.setObjectName("Muted")
            meta_lbl.setStyleSheet("font-size: 10.5px;")
            top.addWidget(meta_lbl)
            bl.addLayout(top)

            ml = QLabel(msg)
            ml.setWordWrap(True)
            ml.setObjectName("SidebarVal")
            ml.setStyleSheet("font-size: 11.5px;")
            bl.addWidget(ml)
            cl.addWidget(box)

        self.body_layout.addWidget(card)
