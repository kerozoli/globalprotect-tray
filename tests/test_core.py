"""Unit tests: run with ``QT_QPA_PLATFORM=offscreen python3 -m unittest``."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from globalprotect_tray.config import DEFAULT_CONFIG, config_path, load_config, save_config
from globalprotect_tray.globalprotect import clean_output, parse_status

try:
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
        for state in ("connected", "disconnected", "connecting", "error"):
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


if __name__ == "__main__":
    unittest.main()
