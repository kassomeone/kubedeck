"""KubeDeck — Obsidian/White & Crimson dark and light themes."""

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
    background-color: #DB0011;
    border-color: #C4000F;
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
    font-family: "Segoe UI", "Inter", system-ui, sans-serif;
    font-size: 13px;
}

QMainWindow, QDialog {
    background-color: #0B0D10;
    color: #E6EDF3;
}

QWidget {
    color: #E6EDF3;
}

/* ── Top Header Bar ── */
QFrame#TopBar {
    background-color: #0E1116;
    border-bottom: 1px solid #1E232B;
}

QFrame#TopBarDivider {
    background-color: #1E232B;
    border: none;
}

QScrollArea#DialogScroll, QWidget#DialogFormHost {
    background-color: #0B0D10;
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
    background-color: #0E1116;
    border-right: 1px solid #1E232B;
}

QLabel#NavSection {
    color: #6E7681;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.9px;
    padding: 12px 14px 4px 14px;
}

QPushButton#NavItem {
    background-color: transparent;
    color: #9AA5B1;
    border: none;
    border-left: 2px solid transparent;
    border-radius: 6px;
    text-align: left;
    padding: 7px 12px;
    margin: 1px 8px;
    font-size: 13px;
    font-weight: 500;
}

QPushButton#NavItem:hover {
    background-color: #161B22;
    color: #E6EDF3;
}

QPushButton#NavItem:checked {
    background-color: #221113;
    color: #FF5C6C;
    border-left: 2px solid #DB0011;
    font-weight: 600;
}

QFrame#SidebarFooter {
    background-color: #0B0D10;
    border-top: 1px solid #1E232B;
}

/* ── Workspace & Content Surfaces ── */
QFrame#ContentArea {
    background-color: #0B0D10;
}

QFrame#TableCard {
    background-color: #10141A;
    border: 1px solid #1E232B;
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
    border-color: #DB0011;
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
    background-color: #DB0011;
    border: 1px solid #EF233C;
    color: #FFFFFF;
    font-weight: 600;
    padding: 7px 15px;
}

QPushButton#PrimaryButton:hover {
    background-color: #B8000E;
    border-color: #FF4D5E;
}

QPushButton#PrimaryButton:pressed {
    background-color: #99000C;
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
    border: 1px solid #DB0011;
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
    border-color: #DB0011;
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
    border-bottom: 1px solid #1E232B;
}

/* ── Inspector Drawer & Underline Tabs ── */
QFrame#DrawerFrame {
    background-color: #0E1116;
    border: 1px solid #1E232B;
    border-radius: 10px;
}

QFrame#DrawerSubBar {
    background-color: #0E1116;
    border-bottom: 1px solid #1A1F26;
    margin-top: 6px;
}

QTabWidget::pane {
    border: 0px solid transparent;
    border-top: 1px solid #1E232B;
    background-color: #0B0D10;
    margin-top: -1px;
}

QTabBar {
    background-color: #0E1116;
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
    color: #FF5C6C;
    border-bottom: 2px solid #DB0011;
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
    background-color: #0E1116;
    border: 1px solid #1E232B;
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
    background-color: #0B0D10;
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
    background: #DB0011;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background: #FFFFFF;
    border: 1px solid #DB0011;
    width: 12px;
    height: 12px;
    margin: -4px 0;
    border-radius: 6px;
}

QSlider::handle:horizontal:hover {
    background: #FFFFFF;
}
"""

LIGHT_QSS = """
* {
    font-family: "Segoe UI", "Inter", system-ui, sans-serif;
    font-size: 13px;
}

QMainWindow, QDialog {
    background-color: #F4F5F7;
    color: #111827;
}

QWidget {
    color: #111827;
}

QFrame#TopBar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #E5E7EB;
}

QFrame#TopBarDivider {
    background-color: #E5E7EB;
    border: none;
}

QScrollArea#DialogScroll, QWidget#DialogFormHost {
    background-color: #F4F5F7;
    border: none;
}

QLabel#SectionHeading {
    color: #111827;
    font-size: 13px;
    font-weight: 700;
    margin-top: 8px;
    margin-bottom: 2px;
}

QLabel#DialogTitle {
    color: #111827;
    font-size: 15px;
    font-weight: 700;
}

QLabel#HeroTitle {
    color: #111827;
    font-size: 22px;
    font-weight: 700;
    letter-spacing: -0.4px;
}

QLabel#ProfileCardTitle {
    color: #111827;
    font-weight: 600;
    font-size: 13px;
}

QLabel#BrandTitle {
    color: #111827;
    font-size: 14px;
    font-weight: 700;
    letter-spacing: -0.2px;
}

QLabel#BrandSub {
    color: #6B7280;
    font-size: 11px;
    font-weight: 500;
}

QFrame#SidebarPanel {
    background-color: #FFFFFF;
    border-right: 1px solid #E5E7EB;
}

QLabel#NavSection {
    color: #6B7280;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.9px;
    padding: 12px 14px 4px 14px;
}

QPushButton#NavItem {
    background-color: transparent;
    color: #374151;
    border: none;
    border-left: 2px solid transparent;
    border-radius: 6px;
    text-align: left;
    padding: 7px 12px;
    margin: 1px 8px;
    font-size: 13px;
    font-weight: 500;
}

QPushButton#NavItem:hover {
    background-color: #F3F4F6;
    color: #111827;
}

QPushButton#NavItem:checked {
    background-color: #FFF1F2;
    color: #DB0011;
    border-left: 2px solid #DB0011;
    font-weight: 600;
}

QFrame#SidebarFooter {
    background-color: #FFFFFF;
    border-top: 1px solid #E5E7EB;
}

QFrame#ContentArea {
    background-color: #F4F5F7;
}

QFrame#TableCard, QFrame#DrawerFrame {
    background-color: #FFFFFF;
    border: 1px solid #E5E7EB;
    border-radius: 10px;
}

QFrame#DrawerSubBar {
    background-color: #F9FAFB;
    border-bottom: 1px solid #E5E7EB;
    margin-top: 6px;
}

QFrame#HeroCard {
    background-color: #FFFFFF;
    border: 1px solid #E5E7EB;
    border-radius: 14px;
}

QFrame#ProfileCard {
    background-color: #F9FAFB;
    border: 1px solid #E5E7EB;
    border-radius: 10px;
}

QFrame#ProfileCard:hover {
    background-color: #FFF1F2;
    border-color: #DB0011;
}

QLabel#PageTitle {
    color: #111827;
    font-size: 18px;
    font-weight: 700;
    letter-spacing: -0.3px;
}

QLabel#CountPill {
    background-color: #FFFFFF;
    color: #4B5563;
    border: 1px solid #E5E7EB;
    border-radius: 10px;
    padding: 2px 9px;
    font-size: 11px;
    font-weight: 600;
}

QLabel#TunnelPill {
    background-color: #FFF1F2;
    color: #B8000E;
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
    color: #6B7280;
    border: 1px solid #E5E7EB;
    border-radius: 13px;
    padding: 0 11px;
    font-size: 11px;
    font-weight: 600;
}

QLabel#FieldLabel {
    color: #6B7280;
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}

QLabel#Muted {
    color: #6B7280;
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
    color: #111827;
}

QPushButton:disabled {
    color: #9CA3AF;
    background-color: #F3F4F6;
    border-color: #E5E7EB;
}

QPushButton#PrimaryButton {
    background-color: #DB0011;
    border: 1px solid #C4000F;
    color: #FFFFFF;
    font-weight: 600;
    padding: 7px 15px;
}

QPushButton#PrimaryButton:hover {
    background-color: #B8000E;
}

QPushButton#GhostButton {
    background-color: transparent;
    border: 1px solid transparent;
    color: #4B5563;
    padding: 5px 9px;
}

QPushButton#GhostButton:hover {
    background-color: #F3F4F6;
    color: #111827;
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
    border: 1px solid #E5E7EB;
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
    background-color: #FFF1F2;
    border: 1px solid #DB0011;
    color: #111827;
}

QLineEdit, QComboBox, QSpinBox, QTimeEdit {
    background-color: #FFFFFF;
    color: #111827;
    border: 1px solid #D1D5DB;
    border-radius: 7px;
    padding: 6px 10px;
    selection-background-color: #DB0011;
    selection-color: #FFFFFF;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QTimeEdit:focus {
    border-color: #DB0011;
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
    color: #111827;
    border: 1px solid #E5E7EB;
    border-radius: 6px;
    padding: 4px;
    selection-background-color: #FFF1F2;
    selection-color: #B8000E;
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
    selection-background-color: #FFF1F2;
    selection-color: #111827;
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
    background-color: #FFF1F2;
    color: #111827;
}

QHeaderView::section {
    background-color: #F9FAFB;
    color: #6B7280;
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.6px;
    padding: 9px 12px;
    border: none;
    border-bottom: 1px solid #E5E7EB;
}

QTabWidget::pane {
    border: 0px solid transparent;
    border-top: 1px solid #E5E7EB;
    background-color: #FFFFFF;
    margin-top: -1px;
}

QTabBar {
    background-color: #FFFFFF;
    qproperty-drawBase: 0;
}

QTabBar::tab {
    background-color: transparent;
    color: #6B7280;
    padding: 5px 12px;
    border: none;
    border-bottom: 2px solid transparent;
    font-weight: 500;
    font-size: 12px;
}

QTabBar::tab:hover {
    color: #111827;
}

QTabBar::tab:selected {
    color: #DB0011;
    border-bottom: 2px solid #DB0011;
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
    border: 1px solid #E5E7EB;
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
    background-color: #FFF1F2;
    color: #111827;
    border: 1px solid #FDA4AF;
}

QMenu {
    background-color: #FFFFFF;
    border: 1px solid #E5E7EB;
    border-radius: 8px;
    padding: 5px;
    color: #111827;
}

QMenu::item {
    padding: 6px 20px 6px 12px;
    border-radius: 5px;
}

QMenu::item:selected {
    background-color: #FFF1F2;
    color: #B8000E;
}

QMenu::separator {
    height: 1px;
    background-color: #E5E7EB;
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
    background-color: #F4F5F7;
}

QStatusBar {
    background-color: #FFFFFF;
    color: #6B7280;
    border-top: 1px solid #E5E7EB;
    font-size: 11px;
    padding: 2px 10px;
}

QSlider::groove:horizontal {
    height: 4px;
    background: #E5E7EB;
    border-radius: 2px;
}

QSlider::sub-page:horizontal {
    background: #DB0011;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background: #FFFFFF;
    border: 1.5px solid #DB0011;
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
"""
