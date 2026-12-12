"""The system tray application."""

from __future__ import annotations

import shlex
import time
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QTimer
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from .config import load_config
from .globalprotect import GlobalProtect, parse_status
from .icons import icon_for_state
from .settings import SettingsDialog

STATE_LABELS = {
    "connected": "Connected",
    "disconnected": "Disconnected",
    "connecting": "Connecting",
    "ondemand": "On-demand",
    "error": "Unknown",
}


class TrayApplication(QObject):
    def __init__(self) -> None:
        super().__init__()
        self.config = load_config()
        self.state = "error"
        self.status_text = "Checking status…"
        self._user_requested_status = False
        self._first_status = True
        self._connecting_since: float | None = None
        self._terminal_attempt_started: float | None = None
        self._ondemand_handled = False

        self.gp = GlobalProtect(self)
        self.gp.finished.connect(self._on_command_finished)

        self.tray = QSystemTrayIcon(self)
        self.tray.setToolTip("GlobalProtect")

        self.menu = QMenu()
        self.status_action = QAction("Status: checking…", self.menu)
        self.status_action.setEnabled(False)
        self.portal_action = QAction("", self.menu)
        self.portal_action.setEnabled(False)

        self.connect_action = QAction("Connect", self.menu)
        self.connect_action.triggered.connect(lambda: self._start("connect"))
        self.disconnect_action = QAction("Disconnect", self.menu)
        self.disconnect_action.triggered.connect(lambda: self._start("disconnect"))
        self.refresh_action = QAction("Refresh status", self.menu)
        self.refresh_action.triggered.connect(lambda: self.refresh_status(user_requested=True))
        self.reset_action = QAction("Clean up stale connection", self.menu)
        self.reset_action.triggered.connect(self.cleanup_stale)
        self.settings_action = QAction("Settings…", self.menu)
        self.settings_action.triggered.connect(self.open_settings)
        self.quit_action = QAction("Quit", self.menu)
        self.quit_action.triggered.connect(self.quit)

        self.menu.addAction(self.status_action)
        self.menu.addAction(self.portal_action)
        self.menu.addSeparator()
        self.menu.addAction(self.connect_action)
        self.menu.addAction(self.disconnect_action)
        self.menu.addAction(self.refresh_action)
        self.menu.addAction(self.reset_action)
        self.menu.addSeparator()
        self.menu.addAction(self.settings_action)
        self.menu.addAction(self.quit_action)

        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._on_activated)

        self.poll_timer = QTimer(self)
        self.poll_timer.timeout.connect(self.refresh_status)

        self._apply_config()
        self.tray.show()
        QTimer.singleShot(0, self.refresh_status)

    def _apply_config(self) -> None:
        self.tray.setIcon(icon_for_state(self.state, self.config))
        self.portal_action.setText(f"Portal: {self.config['portal']}")
        self._update_status_action()
        interval = max(5, int(self.config.get("poll_interval_seconds", 15)))
        self.poll_timer.start(interval * 1000)

    def _update_status_action(self) -> None:
        label = STATE_LABELS.get(self.state, "Unknown")
        self.status_action.setText(f"Status: {label}")
        details = self.status_text if self.status_text and self.status_text != label else ""
        self.status_action.setToolTip(details)
        self.tray.setToolTip(f"GlobalProtect: {label}\nPortal: {self.config['portal']}")

    def _set_busy(self, busy: bool, action: str = "") -> None:
        if busy and action:
            label = "Connecting…" if action == "connect" else "Disconnecting…"
            if action == "status":
                label = "Checking status…"
            self.status_action.setText(f"Status: {label}")
        else:
            self._update_status_action()

        attempt = self._terminal_attempt_started is not None
        self.connect_action.setEnabled(
            not busy and not attempt and self.state not in ("connected", "connecting")
        )
        self.disconnect_action.setEnabled(
            not busy and (attempt or self.state in ("connected", "connecting"))
        )
        self.refresh_action.setEnabled(not busy)
        self.reset_action.setEnabled(not busy)
        self.settings_action.setEnabled(not busy)

    def _start(self, action: str, retries: int = 0) -> None:
        if self.gp.busy:
            if self.gp.current_action == "status" and retries < 10:
                # Let the background status poll finish instead of racing it
                # for the CLI lock (which yields "already established").
                QTimer.singleShot(400, lambda: self._start(action, retries + 1))
            return

        if action == "connect" and self._terminal_attempt_started is not None:
            self._notify(
                "A connection attempt is already running. "
                "Use 'Clean up stale connection' to abort it.",
                QSystemTrayIcon.MessageIcon.Information,
                force=True,
            )
            return
        if action == "disconnect" and self._terminal_attempt_started is not None:
            self.cleanup_stale()
            return

        if action == "connect" and self.config.get("connect_in_terminal"):
            if self._start_in_terminal():
                return

        if action == "connect":
            self._ensure_gp_html()

        timeout = (
            int(self.config.get("connect_timeout_seconds", 180))
            if action == "connect"
            else 60
        )
        self._set_busy(True, action)
        self.gp.run(action, portal=str(self.config["portal"]), timeout_seconds=timeout)

    def _ensure_gp_html(self) -> None:
        try:
            (Path.home() / "GP_HTML").mkdir(mode=0o700, exist_ok=True)
        except OSError:
            pass

    def _start_in_terminal(self) -> bool:
        command = str(self.config.get("terminal_command") or "konsole -e")
        try:
            parts = shlex.split(command)
        except ValueError:
            parts = []
        if not parts:
            return False

        self._ensure_gp_html()
        args = parts[1:] + ["globalprotect", "connect", "--portal", str(self.config["portal"])]
        started, _pid = QProcess.startDetached(parts[0], args)
        if not started:
            self._notify(
                f"Could not start terminal: {parts[0]}",
                QSystemTrayIcon.MessageIcon.Warning,
                force=True,
            )
            return False

        self._set_busy(True, "connect")
        self._terminal_attempt_started = time.monotonic()
        self._notify(
            "Connect started in a terminal. Complete authentication there.",
            QSystemTrayIcon.MessageIcon.Information,
        )
        QTimer.singleShot(1500, self._end_terminal_wait)
        return True

    def _end_terminal_wait(self) -> None:
        self._set_busy(False)
        self.refresh_status()

    def refresh_status(self, user_requested: bool = False) -> None:
        if self.gp.busy:
            return
        self._user_requested_status = user_requested
        if user_requested:
            self._set_busy(True, "status")
        self.gp.run("status", timeout_seconds=30)

    def _on_command_finished(self, action: str, success: bool, output: str) -> None:
        if action == "status":
            self._on_status(success, output)
            return

        if not success and action == "connect" and output == "Timed out":
            self._notify(
                "Connect timed out. Stopped the stale attempt and reset the connection.",
                QSystemTrayIcon.MessageIcon.Warning,
                force=True,
            )
            self._set_busy(True, "disconnect")
            if not self.gp.run("disconnect", timeout_seconds=30):
                self._set_busy(False)
            return

        if not success and action == "connect" and (
            "already established" in output.lower()
            or "already in use" in output.lower()
        ):
            self._notify(
                "Another GlobalProtect process is active. If the VPN is not working, "
                "use 'Clean up stale connection'.",
                QSystemTrayIcon.MessageIcon.Warning,
                force=True,
            )
            self._set_busy(False)
            QTimer.singleShot(1200, self.refresh_status)
            return

        self._set_busy(False)
        if success:
            self._notify(
                "Connected." if action == "connect" else "Disconnected.",
                QSystemTrayIcon.MessageIcon.Information,
            )
        else:
            self._notify(
                output or f"Command '{action}' failed.",
                QSystemTrayIcon.MessageIcon.Warning,
                force=True,
            )
        QTimer.singleShot(1200, self.refresh_status)

    def _on_status(self, success: bool, output: str) -> None:
        requested = self._user_requested_status
        self._user_requested_status = False
        timeout = int(self.config.get("connect_timeout_seconds", 180))
        now = time.monotonic()

        if not success:
            self.state = "error"
            self.status_text = output or "globalprotect did not report a status."
            lost = self._terminal_attempt_started is not None and (
                now - self._terminal_attempt_started > timeout
            )
            stale = (
                "already established" in output.lower()
                or "already in use" in output.lower()
            )
            if lost:
                self._connecting_since = None
                self._terminal_attempt_started = None
                self.cleanup_stale()
                return
            if stale:
                self.status_text = (
                    "Another GlobalProtect process is active. Use "
                    "'Clean up stale connection' if the VPN is not working."
                )
            self._set_busy(False)
            self.tray.setIcon(icon_for_state(self.state, self.config))
            if requested:
                self._notify(self.status_text, QSystemTrayIcon.MessageIcon.Warning, force=True)
            return

        previous = self.state
        self.state, self.status_text = parse_status(output)

        auto_disconnect_ondemand = False
        if self.state == "ondemand":
            if (
                self.config.get("disconnect_on_demand")
                and not self._ondemand_handled
                and self._terminal_attempt_started is None
            ):
                self._ondemand_handled = True
                auto_disconnect_ondemand = True
        else:
            self._ondemand_handled = False

        if self.state == "connected":
            self._terminal_attempt_started = None
            self._connecting_since = None
        else:
            if self._terminal_attempt_started is not None and (
                now - self._terminal_attempt_started > timeout
            ):
                self._terminal_attempt_started = None
                self.cleanup_stale()
                return
            if self.state != "connecting":
                self._connecting_since = None
            elif self._connecting_since is None:
                self._connecting_since = now
            elif now - self._connecting_since > timeout:
                self._connecting_since = None
                self.cleanup_stale()
                return

        self._set_busy(False)
        self.tray.setIcon(icon_for_state(self.state, self.config))

        if auto_disconnect_ondemand:
            self.status_text = "On-demand is enabled; disconnecting as configured…"
            self._set_busy(True, "disconnect")
            if not self.gp.run("disconnect", timeout_seconds=30):
                self._set_busy(False)
            return

        first = self._first_status
        self._first_status = False
        if not first and self.state != previous and self.config.get("show_notifications", True):
            self._notify(
                f"VPN is now {STATE_LABELS.get(self.state, 'unknown').lower()}.",
                QSystemTrayIcon.MessageIcon.Information,
            )

    def _notify(
        self,
        message: str,
        icon: QSystemTrayIcon.MessageIcon,
        force: bool = False,
    ) -> None:
        if not force and not self.config.get("show_notifications", True):
            return
        self.tray.showMessage("GlobalProtect", message, icon, 5000)

    def cleanup_stale(self) -> None:
        if self.gp.busy:
            return
        self._connecting_since = None
        self._terminal_attempt_started = None
        self._set_busy(True, "disconnect")
        started, _pid = QProcess.startDetached("pkill", ["-x", "globalprotect"])
        if not started:
            self._notify(
                "Could not run pkill. Try 'globalprotect disconnect' manually.",
                QSystemTrayIcon.MessageIcon.Warning,
                force=True,
            )
            self._set_busy(False)
            return
        QTimer.singleShot(800, self._disconnect_after_cleanup)

    def _disconnect_after_cleanup(self) -> None:
        self._notify(
            "Stale process removed. Resetting the connection…",
            QSystemTrayIcon.MessageIcon.Information,
            force=True,
        )
        if not self.gp.run("disconnect", timeout_seconds=30):
            self._set_busy(False)

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.refresh_status(user_requested=True)

    def open_settings(self) -> None:
        dialog = SettingsDialog(self.config)
        if dialog.exec() != SettingsDialog.DialogCode.Accepted:
            return
        self.config = load_config()
        self._apply_config()
        self.refresh_status()

    def quit(self) -> None:
        try:
            self.gp.finished.disconnect(self._on_command_finished)
        except (RuntimeError, TypeError):
            pass
        self.gp.cancel()
        self.poll_timer.stop()
        self.tray.hide()
        self.menu.deleteLater()
        from PySide6.QtWidgets import QApplication

        QApplication.quit()
