"""Entry point for Podline PySide6 desktop Kubernetes client."""

from __future__ import annotations

import ctypes
import sys

# Activate any downloaded delta code patch BEFORE importing app.ui.*
from app.updater import clear_overlay, install_overlay_finder

_overlay_active = install_overlay_finder()

from PySide6.QtWidgets import QApplication

try:
    from app.ui import icons
    from app.ui.main_window import MainWindow, _apply_theme_qss, load_ui_theme
except Exception:
    # Safety net: if a downloaded patch fails to import, revert to built-in code.
    if _overlay_active:
        clear_overlay()
        for mod_name in [k for k in list(sys.modules) if k == "app" or k.startswith("app.")]:
            if mod_name not in ("app.version", "app.updater"):
                sys.modules.pop(mod_name, None)
        from app.ui import icons
        from app.ui.main_window import MainWindow, _apply_theme_qss, load_ui_theme
    else:
        raise


def _set_windows_app_id() -> None:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "podline.desktop.client"
            )
        except Exception:
            pass


def main() -> int:
    _set_windows_app_id()
    app = QApplication(sys.argv)
    app.setApplicationName("Podline")

    app_icon = icons.build_app_icon()
    app.setWindowIcon(app_icon)

    _apply_theme_qss(app, load_ui_theme())

    window = MainWindow()
    window.setWindowIcon(app_icon)
    window.showMaximized()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
