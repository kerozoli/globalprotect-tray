"""Unit tests: run with ``QT_QPA_PLATFORM=offscreen python3 -m unittest``."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import json
import stat
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from globalprotect_tray.config import DEFAULT_CONFIG, config_path, load_config, save_config
from globalprotect_tray.globalprotect import GlobalProtect, clean_output, parse_status

try:
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication

    from globalprotect_tray.icons import bundled_icon_path, icon_for_state

    HAVE_QT = True
except ImportError:  # pragma: no cover - PySide6 is a hard dependency
    HAVE_QT = False


class OutputTests(unittest.TestCase):
    def test_removes_carriage_return_padding(self) -> None:
        raw = "\r                 \rGlobalProtect status: Disconnected\n"
        self.assertEqual(clean_output(raw), "GlobalProtect status: Disconnected")

    def test_removes_ansi_escapes(self) -> None:
        self.assertEqual(clean_output("\x1b[1mConnected\x1b[0m"), "Connected")

    def test_parse_connected(self) -> None:
        self.assertEqual(parse_status("GlobalProtect status: Connected")[0], "connected")

    def test_parse_disconnected_wins_over_substring(self) -> None:
        self.assertEqual(parse_status("GlobalProtect status: Disconnected")[0], "disconnected")

    def test_parse_connecting(self) -> None:
        self.assertEqual(parse_status("GlobalProtect status: Connecting")[0], "connecting")

    def test_parse_retrieving_configuration(self) -> None:
        self.assertEqual(
            parse_status("GlobalProtect status: Retrieving configuration...")[0],
            "connecting",
        )

    def test_parse_on_demand(self) -> None:
        for text in (
            "GlobalProtect status: OnDemand mode.",
            "GlobalProtect status: On-demand",
            "GlobalProtect status: On demand",
        ):
            self.assertEqual(parse_status(text)[0], "ondemand", text)

    def test_parse_unknown(self) -> None:
        self.assertEqual(parse_status("something else")[0], "error")
        self.assertEqual(parse_status("")[0], "error")


class ConfigTests(unittest.TestCase):
    def test_defaults_when_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(
            os.environ, {"XDG_CONFIG_HOME": tmp}
        ):
            self.assertEqual(load_config(), DEFAULT_CONFIG)

    def test_save_and_merge_partial_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(
            os.environ, {"XDG_CONFIG_HOME": tmp}
        ):
            save_config({"portal": "vpn.example.org"})
            loaded = load_config()
            self.assertEqual(loaded["portal"], "vpn.example.org")
            self.assertEqual(loaded["poll_interval_seconds"], DEFAULT_CONFIG["poll_interval_seconds"])
            self.assertEqual(set(loaded["icons"]), set(DEFAULT_CONFIG["icons"]))
            self.assertTrue(config_path().is_file())

    def test_invalid_json_falls_back_to_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(
            os.environ, {"XDG_CONFIG_HOME": tmp}
        ):
            path = config_path()
            path.parent.mkdir(parents=True)
            path.write_text("{not json", encoding="utf-8")
            self.assertEqual(load_config(), DEFAULT_CONFIG)


@unittest.skipUnless(HAVE_QT, "PySide6 is required")
class IconTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_bundled_icons_exist(self) -> None:
        for state in ("connected", "disconnected", "connecting", "ondemand", "error"):
            self.assertTrue(bundled_icon_path(state).is_file(), state)

    def test_custom_png_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            custom = Path(tmp) / "custom.png"
            from PySide6.QtGui import QColor, QPixmap

            pixmap = QPixmap(24, 24)
            pixmap.fill(QColor("magenta"))
            self.assertTrue(pixmap.save(str(custom)))

            icon = icon_for_state("connected", {"icons": {"connected": str(custom)}})
            self.assertFalse(icon.isNull())

    def test_missing_override_falls_back(self) -> None:
        icon = icon_for_state("connected", {"icons": {"connected": "~/nope.png"}})
        self.assertFalse(icon.isNull())


def _write_fake_globalprotect(directory: Path, log: Path) -> None:
    script = directory / "globalprotect"
    script.write_text(
        "#!/usr/bin/env bash\n"
        f'echo "$1 $*" >> "{log}"\n'
        'case "$1" in\n'
        '  show) echo "GlobalProtect status: Disconnected" ;;\n'
        "  connect) sleep 30 ;;\n"
        '  disconnect) echo "reset" ;;\n'
        "esac\n",
        encoding="utf-8",
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR)


@unittest.skipUnless(HAVE_QT, "PySide6 is required")
class TimeoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_command_timeout_kills_process(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            _write_fake_globalprotect(tmp_path, tmp_path / "calls.log")
            env = {"PATH": f"{tmp}:{os.environ.get('PATH', '')}"}
            with mock.patch.dict(os.environ, env):
                gp = GlobalProtect()
                results = []
                loop = QEventLoop()
                gp.finished.connect(
                    lambda action, ok, out: (results.append((action, ok, out)), loop.quit())
                )
                self.assertTrue(gp.run("connect", portal="vpn.test", timeout_seconds=1))
                QTimer.singleShot(5000, loop.quit)
                loop.exec()
                self.assertEqual(results, [("connect", False, "Timed out")])
                self.assertFalse(gp.busy)

    def test_tray_resets_connection_after_timeout(self) -> None:
        from globalprotect_tray.tray import TrayApplication

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            log = tmp_path / "calls.log"
            _write_fake_globalprotect(tmp_path, log)
            config_dir = tmp_path / "config" / "globalprotect-tray"
            config_dir.mkdir(parents=True)
            (config_dir / "config.json").write_text(
                json.dumps(
                    {
                        "portal": "vpn.test",
                        "poll_interval_seconds": 5,
                        "connect_timeout_seconds": 1,
                        "show_notifications": False,
                        "connect_in_terminal": False,
                    }
                ),
                encoding="utf-8",
            )
            env = {
                "PATH": f"{tmp}:{os.environ.get('PATH', '')}",
                "XDG_CONFIG_HOME": str(tmp_path / "config"),
            }
            with mock.patch.dict(os.environ, env):
                tray = TrayApplication()
                tray._start("connect")
                loop = QEventLoop()
                QTimer.singleShot(5000, loop.quit)
                loop.exec()
                calls = log.read_text(encoding="utf-8") if log.exists() else ""
                tray.poll_timer.stop()
                tray.gp.cancel()
                self.assertIn("connect connect --portal vpn.test", calls)
                self.assertIn("disconnect disconnect", calls)

    def test_tray_disconnects_on_ondemand_when_configured(self) -> None:
        from globalprotect_tray.tray import TrayApplication

        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp) / "config" / "globalprotect-tray"
            config_dir.mkdir(parents=True)
            (config_dir / "config.json").write_text(
                json.dumps(
                    {
                        "portal": "vpn.test",
                        "show_notifications": False,
                        "disconnect_on_demand": True,
                    }
                ),
                encoding="utf-8",
            )
            env = {"XDG_CONFIG_HOME": str(Path(tmp) / "config")}
            with mock.patch.dict(os.environ, env), mock.patch(
                "globalprotect_tray.tray.QTimer.singleShot"
            ):
                tray = TrayApplication()
                with mock.patch.object(tray.gp, "run", return_value=True) as run:
                    tray._on_status(True, "GlobalProtect status: OnDemand mode.")
                    run.assert_called_once_with("disconnect", timeout_seconds=30)
                tray.poll_timer.stop()

    def test_tray_does_not_disconnect_on_stale_connect_error(self) -> None:
        from globalprotect_tray.tray import TrayApplication

        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp) / "config" / "globalprotect-tray"
            config_dir.mkdir(parents=True)
            (config_dir / "config.json").write_text(
                json.dumps({"portal": "vpn.test", "show_notifications": False}),
                encoding="utf-8",
            )
            env = {"XDG_CONFIG_HOME": str(Path(tmp) / "config")}
            with mock.patch.dict(os.environ, env), mock.patch(
                "globalprotect_tray.tray.QTimer.singleShot"
            ):
                tray = TrayApplication()
                with mock.patch(
                    "globalprotect_tray.tray.QProcess.startDetached"
                ) as start, mock.patch.object(tray.gp, "run") as run:
                    tray._on_command_finished(
                        "connect",
                        False,
                        "Unable to establish a new GlobalProtect connection as a "
                        "GlobalProtect connection is already established.",
                    )
                    start.assert_not_called()
                    run.assert_not_called()
                tray.poll_timer.stop()

    def test_tray_cleans_stuck_connecting_status(self) -> None:
        from globalprotect_tray.tray import TrayApplication

        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp) / "config" / "globalprotect-tray"
            config_dir.mkdir(parents=True)
            (config_dir / "config.json").write_text(
                json.dumps(
                    {
                        "portal": "vpn.test",
                        "connect_timeout_seconds": 1,
                        "show_notifications": False,
                    }
                ),
                encoding="utf-8",
            )
            env = {"XDG_CONFIG_HOME": str(Path(tmp) / "config")}
            with mock.patch.dict(os.environ, env), mock.patch(
                "globalprotect_tray.tray.QTimer.singleShot"
            ):
                tray = TrayApplication()
                with mock.patch(
                    "globalprotect_tray.tray.QProcess.startDetached",
                    return_value=(True, 1),
                ) as start, mock.patch.object(tray.gp, "run", return_value=True) as run:
                    tray._on_status(True, "GlobalProtect status: Connecting")
                    tray._connecting_since = time.monotonic() - 2
                    tray._on_status(True, "GlobalProtect status: Connecting")
                    start.assert_called_once_with("pkill", ["-x", "globalprotect"])
                    tray._disconnect_after_cleanup()
                    run.assert_called_once_with("disconnect", timeout_seconds=30)
                tray.poll_timer.stop()

    def test_tray_times_out_terminal_attempt(self) -> None:
        from globalprotect_tray.tray import TrayApplication

        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp) / "config" / "globalprotect-tray"
            config_dir.mkdir(parents=True)
            (config_dir / "config.json").write_text(
                json.dumps(
                    {
                        "portal": "vpn.test",
                        "connect_timeout_seconds": 1,
                        "show_notifications": False,
                    }
                ),
                encoding="utf-8",
            )
            env = {"XDG_CONFIG_HOME": str(Path(tmp) / "config")}
            with mock.patch.dict(os.environ, env), mock.patch(
                "globalprotect_tray.tray.QTimer.singleShot"
            ):
                tray = TrayApplication()
                with mock.patch(
                    "globalprotect_tray.tray.QProcess.startDetached",
                    return_value=(True, 1),
                ) as start, mock.patch.object(tray.gp, "run", return_value=True) as run:
                    tray._terminal_attempt_started = time.monotonic() - 2
                    tray._on_status(True, "GlobalProtect status: Disconnected")
                    start.assert_called_once_with("pkill", ["-x", "globalprotect"])
                    tray._disconnect_after_cleanup()
                    run.assert_called_once_with("disconnect", timeout_seconds=30)
                tray.poll_timer.stop()


if __name__ == "__main__":
    unittest.main()
