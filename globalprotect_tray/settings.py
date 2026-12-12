"""Settings dialog for portal, polling and per-state tray icons."""

from __future__ import annotations

import copy
from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .config import DEFAULT_CONFIG, STATES, save_config
from .icons import icon_for_state

STATE_LABELS = {
    "connected": "Connected",
    "disconnected": "Disconnected",
    "connecting": "Connecting",
    "ondemand": "On-demand",
    "error": "Unknown / error",
}


class IconRow(QWidget):
    changed = Signal()

    def __init__(self, state: str, path: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.state = state
        self._path = path

        self.preview = QLabel(self)
        self.preview.setFixedSize(40, 40)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.edit = QLineEdit(path, self)
        self.edit.setPlaceholderText("Bundled icon")
        self.edit.setClearButtonEnabled(True)
        self.edit.textChanged.connect(self._on_text_changed)

        browse = QPushButton("Browse…", self)
        browse.clicked.connect(self._browse)
        default = QPushButton("Default", self)
        default.clicked.connect(self._reset)
        default.setToolTip("Use the bundled icon for this state")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.preview)
        layout.addWidget(self.edit, 1)
        layout.addWidget(browse)
        layout.addWidget(default)

        self._refresh_preview()

    def _on_text_changed(self, text: str) -> None:
        self._path = text
        self._refresh_preview()
        self.changed.emit()

    def _browse(self) -> None:
        start = str(Path(self._path).expanduser().parent) if self._path else str(Path.home())
        filename, _ = QFileDialog.getOpenFileName(
            self,
            f"Select icon for {STATE_LABELS[self.state].lower()} state",
            start,
            "Images (*.png *.svg *.xpm *.jpg *.jpeg *.webp *.ico);;All files (*)",
        )
        if filename:
            self.edit.setText(filename)

    def _reset(self) -> None:
        self.edit.clear()

    def _refresh_preview(self) -> None:
        icon = icon_for_state(self.state, {"icons": {self.state: self._path}})
        self.preview.setPixmap(icon.pixmap(QSize(32, 32)))

    def value(self) -> str:
        return self.edit.text().strip()


class SettingsDialog(QDialog):
    def __init__(self, config: dict, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("GlobalProtect Tray Settings")
        self.setMinimumWidth(560)
        self._config = copy.deepcopy(config)
        self._rows: dict[str, IconRow] = {}

        portal_row = QFormLayout()
        self.portal = QLineEdit(str(self._config.get("portal", "")), self)
        self.portal.setPlaceholderText("vpn.example.com")
        portal_row.addRow("Portal address:", self.portal)

        self.interval = QSpinBox(self)
        self.interval.setRange(5, 3600)
        self.interval.setSuffix(" s")
        self.interval.setValue(int(self._config.get("poll_interval_seconds", 15)))
        self.interval.setToolTip("How often the connection status is refreshed")
        portal_row.addRow("Status poll interval:", self.interval)

        self.notifications = QCheckBox("Show desktop notifications on state changes", self)
        self.notifications.setChecked(bool(self._config.get("show_notifications", True)))
        portal_row.addRow("", self.notifications)

        self.disconnect_ondemand = QCheckBox(
            "Stay disconnected (disconnect automatically in on-demand mode)", self
        )
        self.disconnect_ondemand.setChecked(
            bool(self._config.get("disconnect_on_demand", False))
        )
        portal_row.addRow("", self.disconnect_ondemand)

        self.terminal = QCheckBox("Run connect in a terminal (for SSO / password prompts)", self)
        self.terminal.setChecked(bool(self._config.get("connect_in_terminal", False)))
        self.terminal.toggled.connect(self._sync_terminal)
        portal_row.addRow("", self.terminal)

        self.terminal_command = QLineEdit(str(self._config.get("terminal_command", "")), self)
        self.terminal_command.setPlaceholderText("konsole -e")
        portal_row.addRow("Terminal command:", self.terminal_command)

        general = QGroupBox("Connection", self)
        general.setLayout(portal_row)

        icon_grid = QGridLayout()
        for row, state in enumerate(STATES):
            label = QLabel(STATE_LABELS[state] + ":", self)
            widget = IconRow(state, str(self._config.get("icons", {}).get(state, "")), self)
            self._rows[state] = widget
            icon_grid.addWidget(label, row, 0)
            icon_grid.addWidget(widget, row, 1)
        icon_grid.setColumnStretch(1, 1)

        icons = QGroupBox("Tray icons (PNG or any format Qt can load)", self)
        icons.setLayout(icon_grid)

        hint = QLabel(
            "Leave a field empty to use the bundled icon. Changes apply as soon as you save.",
            self,
        )
        hint.setWordWrap(True)
        hint.setEnabled(False)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(general)
        layout.addWidget(icons, 1)
        layout.addWidget(hint)
        layout.addWidget(buttons)

        self._sync_terminal(self.terminal.isChecked())

    def _sync_terminal(self, enabled: bool) -> None:
        self.terminal_command.setEnabled(enabled)
        if enabled and not self.terminal_command.text().strip():
            self.terminal_command.setText("konsole -e")

    def _save(self) -> None:
        portal = self.portal.text().strip()
        if not portal:
            QMessageBox.warning(self, "Invalid portal", "The portal address cannot be empty.")
            self.portal.setFocus()
            return
        terminal_command = self.terminal_command.text().strip()
        if self.terminal.isChecked() and not terminal_command:
            QMessageBox.warning(
                self,
                "Invalid terminal command",
                "Provide a terminal launch command, for example “konsole -e”.",
            )
            self.terminal_command.setFocus()
            return

        self._config["portal"] = portal
        self._config["poll_interval_seconds"] = self.interval.value()
        self._config["show_notifications"] = self.notifications.isChecked()
        self._config["disconnect_on_demand"] = self.disconnect_ondemand.isChecked()
        self._config["connect_in_terminal"] = self.terminal.isChecked()
        self._config["terminal_command"] = terminal_command or DEFAULT_CONFIG["terminal_command"]
        self._config["icons"] = {state: row.value() for state, row in self._rows.items()}

        try:
            save_config(self._config)
        except OSError as error:
            QMessageBox.critical(self, "Could not save settings", str(error))
            return
        self.accept()
