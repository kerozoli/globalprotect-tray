"""Configuration loading and saving.

The configuration lives in ``$XDG_CONFIG_HOME/globalprotect-tray/config.json``
(usually ``~/.config/globalprotect-tray/config.json``). It is created on first
save and unknown keys are preserved when the file is rewritten.
"""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any

APP_NAME = "globalprotect-tray"

STATES = ("connected", "disconnected", "connecting", "ondemand", "error")

DEFAULT_CONFIG: dict[str, Any] = {
    "portal": "vpn.epam.com",
    "poll_interval_seconds": 15,
    "connect_timeout_seconds": 180,
    "show_notifications": True,
    # The portal may put the client into on-demand standby at login. When
    # enabled, the tray runs `globalprotect disconnect` as soon as that state
    # is detected, so the session starts disconnected.
    "disconnect_on_demand": False,
    # Interactive SSO / credential prompts need a terminal. When enabled the
    # connect command is launched in the configured terminal emulator instead
    # of being captured silently.
    "connect_in_terminal": False,
    "terminal_command": "konsole -e",
    # Per-state tray icon. Empty string (or a missing file) falls back to the
    # bundled PNG for that state.
    "icons": {state: "" for state in STATES},
}


def config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / APP_NAME


def config_path() -> Path:
    return config_dir() / "config.json"


def _merge(defaults: Any, loaded: Any) -> Any:
    if isinstance(defaults, dict) and isinstance(loaded, dict):
        merged = copy.deepcopy(defaults)
        for key, value in loaded.items():
            merged[key] = _merge(defaults.get(key), value) if key in defaults else value
        return merged
    return loaded


def load_config() -> dict[str, Any]:
    path = config_path()
    try:
        with path.open("r", encoding="utf-8") as handle:
            loaded = json.load(handle)
    except FileNotFoundError:
        return copy.deepcopy(DEFAULT_CONFIG)
    except (OSError, json.JSONDecodeError):
        return copy.deepcopy(DEFAULT_CONFIG)
    if not isinstance(loaded, dict):
        return copy.deepcopy(DEFAULT_CONFIG)
    return _merge(DEFAULT_CONFIG, loaded)


def save_config(config: dict[str, Any]) -> Path:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    with tmp.open("w", encoding="utf-8") as handle:
        json.dump(config, handle, indent=2, sort_keys=True)
        handle.write("\n")
    os.replace(tmp, path)
    return path
