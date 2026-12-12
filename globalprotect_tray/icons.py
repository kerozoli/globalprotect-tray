"""Tray icon resolution with per-state PNG overrides."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QIcon

ASSETS_DIR = Path(__file__).resolve().parent / "assets"

THEME_FALLBACKS = {
    "connected": "network-vpn",
    "disconnected": "network-offline",
    "connecting": "network-connecting",
    "ondemand": "network-connect",
    "error": "dialog-error",
}


def bundled_icon_path(state: str) -> Path:
    return ASSETS_DIR / f"gp-{state}.png"


def icon_for_state(state: str, config: dict) -> QIcon:
    """Return the configured icon for ``state``, else the bundled one.

    ``config["icons"][state]`` may be any absolute or ``~`` path to a PNG (or
    another image format Qt understands). Missing or invalid paths fall back
    to the bundled asset and then to the icon theme.
    """
    icons = config.get("icons") or {}
    custom = str(icons.get(state) or "").strip()
    if custom:
        candidate = Path(custom).expanduser()
        if candidate.is_file():
            return QIcon(str(candidate))

    bundled = bundled_icon_path(state)
    if bundled.is_file():
        return QIcon(str(bundled))

    theme_name = THEME_FALLBACKS.get(state, "network-vpn")
    theme_icon = QIcon.fromTheme(theme_name)
    if not theme_icon.isNull():
        return theme_icon
    return QIcon.fromTheme("network-vpn")
