"""Module entry point: ``python -m globalprotect_tray``."""

from __future__ import annotations

import sys

from PySide6.QtCore import QLockFile
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from .config import config_dir
from .globalprotect import GlobalProtect
from .tray import TrayApplication


def main() -> int:
    QApplication.setApplicationName("globalprotect-tray")
    QApplication.setApplicationDisplayName("GlobalProtect Tray")
    QApplication.setOrganizationName("globalprotect-tray")
    QApplication.setDesktopFileName("globalprotect-tray")

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    if not QSystemTrayIcon.isSystemTrayAvailable():
        print("No system tray is available in this session.", file=sys.stderr)
        return 1
    if not GlobalProtect.available():
        print(
            "The 'globalprotect' command was not found on PATH. "
            "Install the GlobalProtect Linux client first.",
            file=sys.stderr,
        )
        return 1

    try:
        config_dir().mkdir(parents=True, exist_ok=True)
    except OSError as error:
        print(f"Cannot create config directory: {error}", file=sys.stderr)
        return 1

    lock = QLockFile(str(config_dir() / "tray.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        print("GlobalProtect Tray is already running.", file=sys.stderr)
        return 1

    tray = TrayApplication()
    exit_code = app.exec()
    del tray
    lock.unlock()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
