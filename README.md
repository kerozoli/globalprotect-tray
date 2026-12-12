# GlobalProtect Tray

A small KDE/Plasma (Qt 6) system tray controller for the Palo Alto
**GlobalProtect** Linux command line client. It shows the live VPN state in
the tray, lets you connect/disconnect without a terminal, and supports
per-state custom PNG icons.

It drives exactly these commands:

| Tray action | Command |
|-------------|---------|
| status poll | `globalprotect show --status` |
| Connect | `globalprotect connect --portal <portal>` |
| Disconnect | `globalprotect disconnect` |

The portal address is configurable, and the tray icon changes with the
connection state.

## Requirements

- Linux with KDE Plasma (or any desktop with a system tray) and Qt 6
- Python 3.9+
- PySide6
- The `globalprotect` CLI on `PATH`

On Fedora the Qt binding is available as `python3-pyside6`.

## Run from source

```bash
python3 -m globalprotect_tray
```

The tray needs a running graphical session; it will report if no system tray
is available.

## Install

```bash
./install.sh              # app launcher + menu entry
./install.sh --autostart  # additionally start the tray at login
```

The script uses `pipx` when available (with system site packages so the
system PySide6 is reused), otherwise it creates a private virtualenv in
`~/.local/share/globalprotect-tray/venv`.

After installing you can run `globalprotect-tray` or pick **GlobalProtect
Tray** from the application menu.

## Configuration

Settings are stored in:

```
${XDG_CONFIG_HOME:-~/.config}/globalprotect-tray/config.json
```

You can edit them from the tray menu (**Settings…**) or by hand. Unknown keys
are preserved.

```json
{
  "portal": "vpn.epam.com",
  "poll_interval_seconds": 15,
  "connect_timeout_seconds": 180,
  "show_notifications": true,
  "connect_in_terminal": false,
  "terminal_command": "konsole -e",
  "icons": {
    "connected": "",
    "disconnected": "",
    "connecting": "",
    "error": ""
  }
}
```

| Key | Meaning |
|-----|---------|
| `portal` | Portal host passed to `globalprotect connect --portal`. |
| `poll_interval_seconds` | How often the status is refreshed (minimum 5). |
| `connect_timeout_seconds` | Give-up time for the connect command. |
| `show_notifications` | Desktop notifications on state changes. Errors are always shown. |
| `connect_in_terminal` | Launch `connect` in a terminal so interactive SSO or password prompts work. |
| `terminal_command` | Terminal launcher used for the above, e.g. `konsole -e` or `xterm -e`. |
| `icons.*` | Per-state icon path. Empty means the bundled icon. |

### Dynamic tray icons

The icon is selected from the current state on every status change:

- `connected`
- `disconnected`
- `connecting`
- `error` (command failed or the status could not be parsed)

Each value in `icons` may be an absolute path or a `~` path to a **PNG** (any
format Qt can load also works: SVG, XPM, JPG, WebP, ICO). If the path is empty
or the file does not exist, the bundled PNG for that state is used, then the
icon theme as a last resort. Changes apply as soon as you save the settings
dialog.

Bundled icons live in `globalprotect_tray/assets/`. Regenerate them with:

```bash
QT_QPA_PLATFORM=offscreen python3 tools/generate_icons.py
```

### Interactive authentication

Some portals require SSO in a browser or a username/password prompt. Those
prompts cannot be answered by a silent background command, so enable
**Run connect in a terminal** and set the terminal command, for example:

```json
{
  "connect_in_terminal": true,
  "terminal_command": "konsole -e"
}
```

The tray then opens the terminal, runs
`globalprotect connect --portal <portal>` there, and starts polling the status
again.

## Tray menu

- **Status** – current state reported by `globalprotect show --status`
- **Portal** – configured portal address
- **Connect / Disconnect** – run the matching command
- **Refresh status** – immediate status check
- **Settings…** – portal, polling, notifications, terminal mode, icons
- **Quit**

Double-clicking (or single-clicking in some panels) the tray icon refreshes
the status.

## Troubleshooting

- **“Could not start 'globalprotect'”** – the client is not installed or not on
  `PATH` (`which globalprotect`).
- **Status shows “Unknown”** – `globalprotect show --status` produced no
  recognisable state, or exited non-zero. Run it in a terminal to compare the
  output.
- **Connect fails immediately** – try **Run connect in a terminal** in the
  settings so authentication prompts are visible.
- **Only one instance runs** – a lock file in the config directory prevents
  duplicate tray icons.

## Development

```bash
# run without installing
python3 -m globalprotect_tray

# tests (headless Qt)
QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests -v

# regenerate the bundled PNG icons
QT_QPA_PLATFORM=offscreen python3 tools/generate_icons.py
```

Layout:

```
globalprotect_tray/
  __main__.py        entry point and single-instance lock
  tray.py            tray icon, menu, polling and action handling
  globalprotect.py   async QProcess wrapper and status parser
  settings.py        settings dialog
  config.py          JSON config load/save
  icons.py           per-state icon resolution
  assets/            bundled PNG icons
tools/generate_icons.py
tests/test_core.py
```

## License

MIT
