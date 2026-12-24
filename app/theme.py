"""Podline — Modern Light & Midnight Slate Cyan themes."""

from pathlib import Path


def build_qss(
    chevron_svg: str = "",
    check_svg: str = "",
    close_svg: str = "",
    close_hover_svg: str = "",
    theme: str = "dark",
) -> str:
    qss = LIGHT_QSS if theme == "light" else DARK_QSS
    if chevron_svg:
        qss += f"""
QComboBox::down-arrow {{
    image: url("{chevron_svg}");
    width: 12px;
    height: 12px;
}}
"""
    if check_svg:
        qss += f"""
QCheckBox::indicator:checked {{
    image: url("{check_svg}");
    background-color: #0891B2;
    border-color: #0E7490;
}}
"""
    if close_svg:
        qss += f"""
QTabBar::close-button {{
    image: url("{close_svg}");
    width: 12px;
    height: 12px;
    subcontrol-position: right;
    margin-right: 4px;
    border-radius: 4px;
}}
"""
    if close_hover_svg:
        qss += f"""
QTabBar::close-button:hover {{
    image: url("{close_hover_svg}");
}}
"""
    return qss


DARK_QSS = """
* {
    font-family: "Segoe UI Variable Text", "Segoe UI", "Inter", system-ui, sans-serif;
    font-size: 13px;
}

QMainWindow, QDialog {
    background-color: #0F1117;
    color: #E6EDF3;
}

QWidget {
    color: #E6EDF3;
}

/* ── Top Header Bar ── */
QFrame#TopBar {
    background-color: #141720;
    border-bottom: 1px solid #232836;
}

QFrame#TopBarDivider {
    background-color: #232836;
    border: none;
}

QScrollArea#DialogScroll, QWidget#DialogFormHost {
    background-color: #0F1117;
    border: none;
}

QLabel#SectionHeading {
    color: #F0F6FC;
    font-size: 13px;
    font-weight: 700;
    margin-top: 8px;
    margin-bottom: 2px;
}

QLabel#DialogTitle {
    color: #F0F6FC;
    font-size: 15px;
    font-weight: 700;
}

QLabel#HeroTitle {
    color: #F0F6FC;
    font-size: 22px;
    font-weight: 700;
    letter-spacing: -0.4px;
}

QLabel#ProfileCardTitle {
    color: #F0F6FC;
    font-weight: 600;
    font-size: 13px;
}

QLabel#BrandTitle {
    color: #F0F6FC;
    font-size: 14px;
    font-weight: 700;
    letter-spacing: -0.2px;
}

QLabel#BrandSub {
    color: #6E7681;
    font-size: 11px;
    font-weight: 500;
}

/* ── Sidebar ── */
QFrame#SidebarPanel {
    background-color: #141720;
    border-right: 1px solid #232836;
}

QLabel#NavSection {
    color: #6E7681;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.9px;
    padding: 10px 12px 3px 12px;
}

QPushButton#NavItem {
    background-color: transparent;
    color: #9AA5B1;
    border: none;
    border-left: 2px solid transparent;
    border-radius: 6px;
    text-align: left;
    padding: 6px 10px;
    margin: 1px 6px;
    font-size: 12.5px;
    font-weight: 500;
}

QPushButton#NavItem:hover {
    background-color: #161B22;
    color: #E6EDF3;
}

QPushButton#NavItem:checked {
    background-color: #0B2A36;
    color: #22D3EE;
    border-left: 2px solid #0891B2;
    font-weight: 600;
}

QFrame#SidebarFooter {
    background-color: #0F1117;
    border-top: 1px solid #232836;
}

/* ── Workspace & Content Surfaces ── */
QFrame#ContentArea {
    background-color: #0F1117;
}

QFrame#TableCard {
    background-color: #10141A;
    border: 1px solid #232836;
    border-radius: 10px;
}

QFrame#HeroCard {
    background-color: #11151C;
    border: 1px solid #21262E;
    border-radius: 14px;
}

QFrame#ProfileCard {
    background-color: #151A22;
    border: 1px solid #232A35;
    border-radius: 10px;
}

QFrame#ProfileCard:hover {
    background-color: #1C1618;
    border-color: #0891B2;
}

QLabel#PageTitle {
    color: #F0F6FC;
    font-size: 18px;
    font-weight: 700;
    letter-spacing: -0.3px;
}

QLabel#CountPill {
    background-color: #161B22;
    color: #8B949E;
    border: 1px solid #21262E;
    border-radius: 10px;
    padding: 2px 9px;
    font-size: 11px;
    font-weight: 600;
}

QLabel#TunnelPill {
    background-color: #1F1214;
    color: #FCA5A5;
    border: 1px solid #5C1D24;
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 500;
}

QLabel#StatusPillConnected {
    background-color: #0E2921;
    color: #3FB950;
    border: 1px solid #1F5B3D;
    border-radius: 13px;
    padding: 0 11px;
    font-size: 11px;
    font-weight: 600;
}

QLabel#StatusPillDisconnected {
    background-color: #1F191C;
    color: #9AA5B1;
    border: 1px solid #2E343E;
    border-radius: 13px;
    padding: 0 11px;
    font-size: 11px;
    font-weight: 600;
}

QLabel#FieldLabel {
    color: #8B949E;
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}

QLabel#Muted {
    color: #8B949E;
    font-size: 12px;
}

/* ── Buttons ── */
QPushButton {
    background-color: #161B22;
    color: #C9D1D9;
    border: 1px solid #2B313B;
    border-radius: 7px;
    padding: 6px 13px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #1F2630;
    border-color: #3C4452;
    color: #F0F6FC;
}

QPushButton:pressed {
    background-color: #11151B;
}

QPushButton:disabled {
    color: #484F58;
    background-color: #111419;
    border-color: #1C2128;
}

QPushButton#PrimaryButton {
    background-color: #0891B2;
    border: 1px solid #06B6D4;
    color: #FFFFFF;
    font-weight: 600;
    padding: 7px 15px;
}

QPushButton#PrimaryButton:hover {
    background-color: #0E7490;
    border-color: #22D3EE;
}

QPushButton#PrimaryButton:pressed {
    background-color: #155E75;
}

QPushButton#GhostButton {
    background-color: transparent;
    border: 1px solid transparent;
    color: #9AA5B1;
    padding: 5px 9px;
}

QPushButton#GhostButton:hover {
    background-color: #161B22;
    color: #F0F6FC;
}

QPushButton#DangerButton {
    background-color: transparent;
    border: 1px solid #4A2328;
    color: #F87171;
    padding: 6px 12px;
}

QPushButton#DangerButton:hover {
    background-color: #2D1519;
    border-color: #7F1D1D;
    color: #FCA5A5;
}

/* ── Mode Selector Cards in Profile Dialog ── */
QPushButton#ModeCard {
    background-color: #11151C;
    border: 1px solid #232A35;
    border-radius: 9px;
    padding: 8px 10px;
    text-align: left;
    color: #C9D1D9;
    font-size: 12px;
}

QPushButton#ModeCard:hover {
    border: 1px solid #3C4452;
    background-color: #161B24;
}

QPushButton#ModeCard:checked {
    background-color: #221113;
    border: 1px solid #0891B2;
    color: #F0F6FC;
}

/* ── Inputs ── */
QLineEdit, QComboBox, QSpinBox {
    background-color: #0D1117;
    color: #E6EDF3;
    border: 1px solid #252B35;
    border-radius: 7px;
    padding: 6px 10px;
    selection-background-color: #2563EB;
}

QLineEdit:hover, QComboBox:hover, QSpinBox:hover {
    border-color: #363E4B;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border-color: #0891B2;
    background-color: #0B0E14;
}

QComboBox {
    padding-right: 22px;
}

QComboBox::drop-down {
    border: none;
    width: 22px;
}

QComboBox QAbstractItemView {
    background-color: #141921;
    color: #E6EDF3;
    border: 1px solid #2B313B;
    border-radius: 6px;
    padding: 4px;
    selection-background-color: #3B1418;
    selection-color: #F0F6FC;
    outline: none;
}

QCheckBox {
    color: #9AA5B1;
    spacing: 7px;
}

QCheckBox::indicator {
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1px solid #363E4B;
    background-color: #0D1117;
}

QCheckBox::indicator:checked {
    background-color: #2563EB;
    border-color: #3B82F6;
}

/* ── Table ── */
QTableView, QTableWidget {
    background-color: transparent;
    alternate-background-color: #12161E;
    color: #C9D1D9;
    border: none;
    gridline-color: transparent;
    selection-background-color: #2B1417;
    selection-color: #F0F6FC;
    outline: none;
}

QTableWidget::item {
    padding: 6px 12px;
    border-bottom: 1px solid #191E26;
}

QTableWidget::item:hover {
    background-color: #141A24;
}

QTableWidget::item:selected {
    background-color: #2B1417;
    color: #F0F6FC;
}

QHeaderView::section {
    background-color: #10141A;
    color: #6E7681;
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.6px;
    padding: 9px 12px;
    border: none;
    border-bottom: 1px solid #232836;
}

/* ── Inspector Drawer & Underline Tabs ── */
QFrame#DrawerFrame {
    background-color: #141720;
    border: 1px solid #232836;
    border-radius: 10px;
}

QFrame#DrawerSubBar {
    background-color: #141720;
    border-bottom: 1px solid #1A1F26;
    margin-top: 6px;
}

QTabWidget::pane {
    border: 0px solid transparent;
    border-top: 1px solid #232836;
    background-color: #0F1117;
    margin-top: -1px;
}

QTabBar {
    background-color: #141720;
    qproperty-drawBase: 0;
}

QTabBar::tab {
    background-color: transparent;
    color: #8B949E;
    padding: 5px 12px;
    border: none;
    border-bottom: 2px solid transparent;
    font-weight: 500;
    font-size: 12px;
}

QTabBar::tab:hover {
    color: #E6EDF3;
}

QTabBar::tab:selected {
    color: #22D3EE;
    border-bottom: 2px solid #0891B2;
    font-weight: 600;
}

QPlainTextEdit#CodeView {
    font-family: "Cascadia Code", "JetBrains Mono", "Consolas", monospace;
    font-size: 12px;
    background-color: #080A0E;
    color: #D1D9E0;
    border: none;
    padding: 8px 10px;
}

/* ── Profile List ── */
QListWidget#ProfileList {
    background-color: #141720;
    border: 1px solid #232836;
    border-radius: 9px;
    padding: 6px;
    outline: none;
}

QListWidget#ProfileList::item {
    padding: 10px 12px;
    border-radius: 7px;
    margin-bottom: 3px;
    color: #C9D1D9;
}

QListWidget#ProfileList::item:hover {
    background-color: #161B22;
}

QListWidget#ProfileList::item:selected {
    background-color: #221113;
    color: #F0F6FC;
    border: 1px solid #7A1C24;
}

/* ── Context Menu ── */
QMenu {
    background-color: #141921;
    border: 1px solid #2B313B;
    border-radius: 8px;
    padding: 5px;
    color: #E6EDF3;
}

QMenu::item {
    padding: 6px 20px 6px 12px;
    border-radius: 5px;
}

QMenu::item:selected {
    background-color: #3B1418;
    color: #FFFFFF;
}

QMenu::separator {
    height: 1px;
    background-color: #21262E;
    margin: 4px 6px;
}

/* ── Splitter & Scrollbars ── */
QSplitter::handle {
    background-color: transparent;
}

QSplitter::handle:vertical {
    height: 8px;
}

QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background: #252B35;
    border-radius: 4px;
    min-height: 28px;
}

QScrollBar::handle:vertical:hover {
    background: #3B4454;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}

QScrollBar:horizontal {
    background: transparent;
    height: 8px;
}

QScrollBar::handle:horizontal {
    background: #252B35;
    border-radius: 4px;
    min-width: 28px;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0;
}

QStatusBar {
    background-color: #0F1117;
    color: #6E7681;
    border-top: 1px solid #1A1F26;
    font-size: 11px;
    padding: 2px 10px;
}

QSlider::groove:horizontal {
    height: 4px;
    background: #232A35;
    border-radius: 2px;
}

QSlider::sub-page:horizontal {
    background: #0891B2;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background: #FFFFFF;
    border: 1px solid #0891B2;
    width: 12px;
    height: 12px;
    margin: -4px 0;
    border-radius: 6px;
}

QSlider::handle:horizontal:hover {
    background: #FFFFFF;
}

/* ── Resource Inspector Sidebar (Dark) ── */
QFrame#ResourceSidebar {
    background-color: #141720;
    border: 1px solid #232836;
    border-radius: 10px;
}

QFrame#SidebarHeader {
    background-color: #161A24;
    border-bottom: 1px solid #232836;
    border-top-left-radius: 10px;
    border-top-right-radius: 10px;
}

QLabel#SidebarTitle {
    color: #F8FAFC;
    font-size: 15px;
    font-weight: 700;
}

QLabel#KindPill {
    background-color: #0B2A36;
    color: #22D3EE;
    border: 1px solid #155E75;
    border-radius: 6px;
    padding: 2px 8px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.4px;
}

QPushButton#EditToggleBtn {
    background-color: #1E2433;
    border: 1px solid #2D3548;
    color: #E2E8F0;
    border-radius: 6px;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 600;
}

QPushButton#EditToggleBtn:hover {
    border-color: #0891B2;
    color: #22D3EE;
}

QPushButton#EditToggleBtn:checked {
    background-color: #0891B2;
    border-color: #06B6D4;
    color: #FFFFFF;
}

QFrame#SidebarEditBar {
    background-color: #0B2A36;
    border-bottom: 1px solid #155E75;
}

QScrollArea#SidebarScroll, QWidget#SidebarBody {
    background-color: #0F1117;
    border: none;
}

QFrame#SidebarCard {
    background-color: #161922;
    border: 1px solid #232836;
    border-radius: 8px;
}

QLabel#SidebarCardTitle {
    color: #F1F5F9;
    font-size: 12px;
    font-weight: 700;
}

QFrame#SidebarKVRow {
    background-color: #1C202C;
    border: 1px solid #272D3E;
    border-radius: 6px;
}

QLabel#SidebarKey {
    color: #94A3B8;
    font-size: 11.5px;
    font-weight: 600;
}

QLabel#SidebarVal {
    color: #E2E8F0;
    font-size: 12px;
}

QProgressBar#ThinLoader {
    background-color: #1E2433;
    border: none;
    border-radius: 1px;
}

QProgressBar#ThinLoader::chunk {
    background-color: #22D3EE;
    border-radius: 1px;
}
"""

LIGHT_QSS = """
* {
    font-family: "Segoe UI Variable Text", "Segoe UI", "Inter", system-ui, sans-serif;
    font-size: 13px;
}

QMainWindow, QDialog {
    background-color: #F6F8FB;
    color: #0F172A;
}

QWidget {
    color: #0F172A;
}

QFrame#TopBar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #E2E8F0;
}

QFrame#TopBarDivider {
    background-color: #E2E8F0;
    border: none;
}

QScrollArea#DialogScroll, QWidget#DialogFormHost {
    background-color: #F6F8FB;
    border: none;
}

QLabel#SectionHeading {
    color: #0F172A;
    font-size: 13px;
    font-weight: 700;
    margin-top: 8px;
    margin-bottom: 2px;
}

QLabel#DialogTitle {
    color: #0F172A;
    font-size: 15px;
    font-weight: 700;
}

QLabel#HeroTitle {
    color: #0F172A;
    font-size: 22px;
    font-weight: 700;
    letter-spacing: -0.4px;
}

QLabel#ProfileCardTitle {
    color: #0F172A;
    font-weight: 600;
    font-size: 13px;
}

QLabel#BrandTitle {
    color: #0F172A;
    font-size: 14px;
    font-weight: 700;
    letter-spacing: -0.2px;
}

QLabel#BrandSub {
    color: #64748B;
    font-size: 11px;
    font-weight: 500;
}

QFrame#SidebarPanel {
    background-color: #FFFFFF;
    border-right: 1px solid #E2E8F0;
}

QLabel#NavSection {
    color: #64748B;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.9px;
    padding: 10px 12px 3px 12px;
}

QPushButton#NavItem {
    background-color: transparent;
    color: #374151;
    border: none;
    border-left: 2px solid transparent;
    border-radius: 6px;
    text-align: left;
    padding: 6px 10px;
    margin: 1px 6px;
    font-size: 12.5px;
    font-weight: 500;
}

QPushButton#NavItem:hover {
    background-color: #F3F4F6;
    color: #0F172A;
}

QPushButton#NavItem:checked {
    background-color: #ECFEFF;
    color: #0E7490;
    border-left: 2px solid #0891B2;
    font-weight: 600;
}

QFrame#SidebarFooter {
    background-color: #FFFFFF;
    border-top: 1px solid #E2E8F0;
}

QFrame#ContentArea {
    background-color: #F6F8FB;
}

QFrame#TableCard, QFrame#DrawerFrame {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
}

QFrame#DrawerSubBar {
    background-color: #F9FAFB;
    border-bottom: 1px solid #E2E8F0;
    margin-top: 6px;
}

QFrame#HeroCard {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 14px;
}

QFrame#ProfileCard {
    background-color: #F9FAFB;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
}

QFrame#ProfileCard:hover {
    background-color: #ECFEFF;
    border-color: #0891B2;
}

QLabel#PageTitle {
    color: #0F172A;
    font-size: 18px;
    font-weight: 700;
    letter-spacing: -0.3px;
}

QLabel#CountPill {
    background-color: #FFFFFF;
    color: #4B5563;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 2px 9px;
    font-size: 11px;
    font-weight: 600;
}

QLabel#TunnelPill {
    background-color: #ECFEFF;
    color: #0E7490;
    border: 1px solid #FECDD3;
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 500;
}

QLabel#StatusPillConnected {
    background-color: #ECFDF5;
    color: #047857;
    border: 1px solid #A7F3D0;
    border-radius: 13px;
    padding: 0 11px;
    font-size: 11px;
    font-weight: 600;
}

QLabel#StatusPillDisconnected {
    background-color: #F3F4F6;
    color: #64748B;
    border: 1px solid #E2E8F0;
    border-radius: 13px;
    padding: 0 11px;
    font-size: 11px;
    font-weight: 600;
}

QLabel#FieldLabel {
    color: #64748B;
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}

QLabel#Muted {
    color: #64748B;
    font-size: 12px;
}

QPushButton {
    background-color: #FFFFFF;
    color: #374151;
    border: 1px solid #D1D5DB;
    border-radius: 7px;
    padding: 6px 13px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #F9FAFB;
    border-color: #9CA3AF;
    color: #0F172A;
}

QPushButton:disabled {
    color: #9CA3AF;
    background-color: #F3F4F6;
    border-color: #E2E8F0;
}

QPushButton#PrimaryButton {
    background-color: #0891B2;
    border: 1px solid #0E7490;
    color: #FFFFFF;
    font-weight: 600;
    padding: 7px 15px;
}

QPushButton#PrimaryButton:hover {
    background-color: #0E7490;
}

QPushButton#GhostButton {
    background-color: transparent;
    border: 1px solid transparent;
    color: #4B5563;
    padding: 5px 9px;
}

QPushButton#GhostButton:hover {
    background-color: #F3F4F6;
    color: #0F172A;
}

QPushButton#DangerButton {
    background-color: transparent;
    border: 1px solid #FECACA;
    color: #DC2626;
    padding: 6px 12px;
}

QPushButton#DangerButton:hover {
    background-color: #FEF2F2;
    border-color: #F87171;
}

QPushButton#ModeCard {
    background-color: #F9FAFB;
    border: 1px solid #E2E8F0;
    border-radius: 9px;
    padding: 8px 10px;
    text-align: left;
    color: #374151;
    font-size: 12px;
}

QPushButton#ModeCard:hover {
    border: 1px solid #9CA3AF;
    background-color: #F3F4F6;
}

QPushButton#ModeCard:checked {
    background-color: #ECFEFF;
    border: 1px solid #0891B2;
    color: #0F172A;
}

QLineEdit, QComboBox, QSpinBox, QTimeEdit {
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #D1D5DB;
    border-radius: 7px;
    padding: 6px 10px;
    selection-background-color: #0891B2;
    selection-color: #FFFFFF;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QTimeEdit:focus {
    border-color: #0891B2;
}

QComboBox {
    padding-right: 22px;
}

QComboBox::drop-down {
    border: none;
    width: 22px;
}

QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #E2E8F0;
    border-radius: 6px;
    padding: 4px;
    selection-background-color: #ECFEFF;
    selection-color: #0E7490;
    outline: none;
}

QCheckBox {
    color: #374151;
    spacing: 7px;
}

QCheckBox::indicator {
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1px solid #9CA3AF;
    background-color: #FFFFFF;
}

QTableView, QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F9FAFB;
    color: #1F2937;
    border: none;
    gridline-color: transparent;
    selection-background-color: #ECFEFF;
    selection-color: #0F172A;
    outline: none;
}

QTableWidget::item {
    padding: 6px 12px;
    border-bottom: 1px solid #F3F4F6;
}

QTableWidget::item:hover {
    background-color: #F9FAFB;
}

QTableWidget::item:selected {
    background-color: #ECFEFF;
    color: #0F172A;
}

QHeaderView::section {
    background-color: #F9FAFB;
    color: #64748B;
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.6px;
    padding: 9px 12px;
    border: none;
    border-bottom: 1px solid #E2E8F0;
}

QTabWidget::pane {
    border: 0px solid transparent;
    border-top: 1px solid #E2E8F0;
    background-color: #FFFFFF;
    margin-top: -1px;
}

QTabBar {
    background-color: #FFFFFF;
    qproperty-drawBase: 0;
}

QTabBar::tab {
    background-color: transparent;
    color: #64748B;
    padding: 5px 12px;
    border: none;
    border-bottom: 2px solid transparent;
    font-weight: 500;
    font-size: 12px;
}

QTabBar::tab:hover {
    color: #0F172A;
}

QTabBar::tab:selected {
    color: #0E7490;
    border-bottom: 2px solid #0891B2;
    font-weight: 600;
}

QPlainTextEdit#CodeView {
    font-family: "Cascadia Code", "JetBrains Mono", "Consolas", monospace;
    font-size: 12px;
    background-color: #F8FAFC;
    color: #1E293B;
    border: none;
    padding: 8px 10px;
}

QListWidget#ProfileList {
    background-color: #F9FAFB;
    border: 1px solid #E2E8F0;
    border-radius: 9px;
    padding: 6px;
    outline: none;
}

QListWidget#ProfileList::item {
    padding: 10px 12px;
    border-radius: 7px;
    margin-bottom: 3px;
    color: #374151;
}

QListWidget#ProfileList::item:selected {
    background-color: #ECFEFF;
    color: #0F172A;
    border: 1px solid #FDA4AF;
}

QMenu {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    padding: 5px;
    color: #0F172A;
}

QMenu::item {
    padding: 6px 20px 6px 12px;
    border-radius: 5px;
}

QMenu::item:selected {
    background-color: #ECFEFF;
    color: #0E7490;
}

QMenu::separator {
    height: 1px;
    background-color: #E2E8F0;
    margin: 4px 6px;
}

QSplitter {
    background-color: transparent;
}

QSplitter::handle {
    background-color: transparent;
}

QSplitter::handle:vertical {
    height: 10px;
    background-color: #F6F8FB;
}

QStatusBar {
    background-color: #FFFFFF;
    color: #64748B;
    border-top: 1px solid #E2E8F0;
    font-size: 11px;
    padding: 2px 10px;
}

QSlider::groove:horizontal {
    height: 4px;
    background: #E2E8F0;
    border-radius: 2px;
}

QSlider::sub-page:horizontal {
    background: #0891B2;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background: #FFFFFF;
    border: 1.5px solid #0891B2;
    width: 12px;
    height: 12px;
    margin: -4px 0;
    border-radius: 6px;
}

QScrollBar:vertical {
    background: transparent;
    width: 8px;
}

QScrollBar::handle:vertical {
    background: #D1D5DB;
    border-radius: 4px;
    min-height: 28px;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}

QScrollBar:horizontal {
    background: transparent;
    height: 8px;
}

QScrollBar::handle:horizontal {
    background: #D1D5DB;
    border-radius: 4px;
    min-width: 28px;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0;
}

/* ── Resource Inspector Sidebar (Light) ── */
QFrame#ResourceSidebar {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
}

QFrame#SidebarHeader {
    background-color: #FFFFFF;
    border-bottom: 1px solid #E2E8F0;
    border-top-left-radius: 10px;
    border-top-right-radius: 10px;
}

QLabel#SidebarTitle {
    color: #0F172A;
    font-size: 15px;
    font-weight: 700;
}

QLabel#KindPill {
    background-color: #ECFEFF;
    color: #0E7490;
    border: 1px solid #A5F3FC;
    border-radius: 6px;
    padding: 2px 8px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.4px;
}

QPushButton#EditToggleBtn {
    background-color: #F8FAFC;
    border: 1px solid #CBD5E1;
    color: #334155;
    border-radius: 6px;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 600;
}

QPushButton#EditToggleBtn:hover {
    border-color: #0891B2;
    color: #0E7490;
    background-color: #ECFEFF;
}

QPushButton#EditToggleBtn:checked {
    background-color: #0891B2;
    border-color: #0E7490;
    color: #FFFFFF;
}

QFrame#SidebarEditBar {
    background-color: #ECFEFF;
    border-bottom: 1px solid #A5F3FC;
}

QScrollArea#SidebarScroll, QWidget#SidebarBody {
    background-color: #F6F8FB;
    border: none;
}

QFrame#SidebarCard {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
}

QLabel#SidebarCardTitle {
    color: #0F172A;
    font-size: 12px;
    font-weight: 700;
}

QFrame#SidebarKVRow {
    background-color: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 6px;
}

QLabel#SidebarKey {
    color: #64748B;
    font-size: 11.5px;
    font-weight: 600;
}

QLabel#SidebarVal {
    color: #1E293B;
    font-size: 12px;
}

QProgressBar#ThinLoader {
    background-color: #E2E8F0;
    border: none;
    border-radius: 1px;
}

QProgressBar#ThinLoader::chunk {
    background-color: #0891B2;
    border-radius: 1px;
}
"""
