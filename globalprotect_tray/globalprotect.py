"""Thin, asynchronous wrapper around the ``globalprotect`` CLI."""

from __future__ import annotations

import re
from shutil import which

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, QTimer, Signal

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")

KNOWN_ACTIONS = {"status", "connect", "disconnect"}


def clean_output(raw: str) -> str:
    """Strip ANSI escapes and the carriage-return padding the CLI emits."""
    text = ANSI_RE.sub("", raw)
    lines = [line.strip() for line in text.replace("\r", "\n").splitlines()]
    return "\n".join(line for line in lines if line)


def parse_status(raw: str) -> tuple[str, str]:
    """Map ``globalprotect show --status`` output to (state, human text)."""
    text = clean_output(raw)
    lowered = text.lower()
    if "disconnected" in lowered:
        return "disconnected", text
    if (
        "ondemand" in lowered
        or "on-demand" in lowered
        or "on demand" in lowered
    ):
        return "ondemand", text
    if any(
        word in lowered
        for word in (
            "connecting",
            "reconnecting",
            "authenticating",
            "retrieving configuration",
        )
    ):
        return "connecting", text
    if "connected" in lowered:
        return "connected", text
    return "error", text or "Unknown status"


class GlobalProtect(QObject):
    """Runs a single ``globalprotect`` command at a time and reports back."""

    started = Signal(str)
    finished = Signal(str, bool, str)  # action, success, cleaned output

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._process: QProcess | None = None
        self._action = ""
        self._timeout = QTimer(self)
        self._timeout.setSingleShot(True)
        self._timeout.timeout.connect(self._on_timeout)

    @property
    def busy(self) -> bool:
        return self._process is not None

    @property
    def current_action(self) -> str:
        return self._action if self._process is not None else ""

    @staticmethod
    def available() -> bool:
        return which("globalprotect") is not None

    def run(self, action: str, portal: str = "", timeout_seconds: int = 60) -> bool:
        if self._process is not None:
            return False
        if action not in KNOWN_ACTIONS:
            raise ValueError(f"unknown action: {action}")

        args = ["show" if action == "status" else action]
        if action == "status":
            args.append("--status")
        elif action == "connect":
            if not portal:
                raise ValueError("portal is required to connect")
            args.extend(["--portal", portal])

        process = QProcess(self)
        process.setProgram("globalprotect")
        process.setArguments(args)
        process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        process.setProcessEnvironment(QProcessEnvironment.systemEnvironment())
        process.finished.connect(self._on_finished)
        process.errorOccurred.connect(self._on_error)

        self._process = process
        self._action = action
        self._timeout.start(max(1, timeout_seconds) * 1000)
        self.started.emit(action)
        process.start()
        return True

    def cancel(self, message: str = "Cancelled") -> None:
        if self._process is None:
            return
        self._timeout.stop()
        process = self._process
        self._process = None
        process.kill()
        process.waitForFinished(1000)
        self.finished.emit(self._action, False, message)

    def _finish(self, success: bool, output: str) -> None:
        action = self._action
        self._timeout.stop()
        self._process = None
        self.finished.emit(action, success, output)

    def _on_finished(self, exit_code: int, _status: QProcess.ExitStatus) -> None:
        process = self._process
        if process is None:
            return
        raw = bytes(process.readAllStandardOutput()).decode("utf-8", "replace")
        self._finish(exit_code == 0, clean_output(raw))

    def _on_error(self, error: QProcess.ProcessError) -> None:
        if error != QProcess.ProcessError.FailedToStart:
            return
        self._finish(False, "Could not start 'globalprotect'. Is it installed and on PATH?")

    def _on_timeout(self) -> None:
        self.cancel("Timed out")
