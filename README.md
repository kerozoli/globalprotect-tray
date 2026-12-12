# GlobalProtect for KDE Plasma

A KDE Plasma 6 widget (applet) for the Palo Alto **GlobalProtect** Linux
command line client, plus an optional system tray app. The widget is
installed from a local `.plasmoid` file — no store, root or Python install
needed.

It drives exactly these commands:

| Action | Command |
|--------|---------|
| status poll | `globalprotect show --status` |
| Connect | `globalprotect connect --portal <portal>` |
| Disconnect | `globalprotect disconnect` |

The portal address is configurable, and the widget icon changes with the
connection state. Per-state custom PNG icons are supported.

## Requirements

- KDE Plasma 6 (developed against Plasma 6.8)
- The `globalprotect` CLI on `PATH`
- `kpackagetool6` (part of the Plasma tooling) for command-line installation

The optional Python tray app additionally needs Python 3.9+ and PySide6.

## Install the Plasma widget

```bash
./install-widget.sh          # build and install/upgrade for the current user
```

The script builds `dist/globalprotect-tray.plasmoid` and installs it with
`kpackagetool6`. To only build the local installable file:

```bash
./build-widget.sh            # -> dist/globalprotect-tray.plasmoid
```

Then either:

- open **System Settings → Widgets → Get New Widgets… → Install Widget from
  Local File…** and pick `dist/globalprotect-tray.plasmoid`, or
- run `kpackagetool6 --type Plasma/Applet --install dist/globalprotect-tray.plasmoid`.

Finally, right-click the panel or desktop, choose **Add Widgets…**, search
for **GlobalProtect** and add it. Click the icon to open the popup with the
status and the Connect / Disconnect / Refresh buttons.

### Widget settings

Right-click the widget and choose **Configure GlobalProtect…** (or the
settings button in the popup):

- **Portal address** – passed to `globalprotect connect --portal` (default
  `vpn.epam.com`)
- **Status poll interval** – seconds between `show --status` calls
- **Connect timeout** – if a connect attempt lasts longer than this, or the
  status stays on `Connecting` for this long, the widget kills the stale
  `globalprotect` process, runs `globalprotect disconnect` to reset the CLI
  state, and refreshes the status
- **Run connect in a terminal** – for portals that need interactive SSO or a
  password prompt; the terminal command defaults to `konsole --hold -e` so
  the window stays open and shows errors
- **Tray icons** – optional per-state PNG/SVG path with a file picker for
  `connected`, `disconnected`, `connecting` and `error`; empty uses the
  bundled icon

When a status check reports an “already established … by the same user or
another user” error, or the status stays on `Connecting` / `Retrieving
configuration...`, the popup shows a **Clean up stale connection** / **Cancel
connection attempt** button that runs the same kill-and-disconnect reset.
Long status/error text is shortened in the popup so it cannot break the
layout; the full text is available in the tooltip and logs.

The widget's configuration is stored by Plasma in the applet configuration,
not in the JSON file used by the optional tray app.

### Uninstall the widget

```bash
kpackagetool6 --type Plasma/Applet --remove org.kde.plasma.globalprotect
```

## Optional: system tray app

The repository also contains a PySide6 tray application with the same
behavior. It is useful outside Plasma or when you prefer a classic tray icon.
See [Run from source](#run-from-source) and [Install the tray app](#install-the-tray-app).

## Run from source

```bash
python3 -m globalprotect_tray
```

The tray needs a running graphical session; it will report if no system tray
is available.

## Install the tray app

```bash
./install.sh              # app launcher + menu entry
./install.sh --autostart  # additionally start the tray at login
```

The script uses `pipx` when available (with system site packages so the
system PySide6 is reused), otherwise it creates a private virtualenv in
`~/.local/share/globalprotect-tray/venv`.

After installing you can run `globalprotect-tray` or pick **GlobalProtect
Tray** from the application menu.

### Tray app configuration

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
  "terminal_command": "konsole --hold -e",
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
| `connect_timeout_seconds` | Give-up time for the connect command. On timeout the process is killed and `globalprotect disconnect` is run to clear the stale CLI state. |
| `show_notifications` | Desktop notifications on state changes. Errors are always shown. |
| `connect_in_terminal` | Launch `connect` in a terminal so interactive SSO or password prompts work. |
| `terminal_command` | Terminal launcher used for the above, e.g. `konsole --hold -e` or `xterm -hold -e`. Keep the hold flag so errors stay visible. |
| `icons.*` | Per-state icon path. Empty means the bundled icon. |

## Dynamic icons

Both the widget and the tray app select the icon from the current state on
every status change:

- `connected`
- `disconnected`
- `connecting`
- `error` (command failed or the status could not be parsed)

Any value may be an absolute path or a `~` path to a **PNG**; the widget also
accepts `file://` URLs and other formats Qt can load (SVG, XPM, JPG, WebP,
ICO). If the path is empty or the file does not exist, the bundled PNG for
that state is used, then the icon theme as a last resort.

Bundled icons live in `plasmoid/contents/icons/` (widget) and
`globalprotect_tray/assets/` (tray app). Regenerate them with:

```bash
QT_QPA_PLATFORM=offscreen python3 tools/generate_icons.py
```

## Interactive authentication

Some portals require SSO in a browser or a username/password prompt. Those
prompts cannot be answered by a silent background command, so enable **Run
connect in a terminal** (widget) or `connect_in_terminal` (tray app) and set
the terminal command, for example `konsole --hold -e`. The hold flag keeps
the terminal open after the command exits, so you can read the error or the
authentication prompt. Both the widget and the tray app create
`~/GP_HTML` before connecting: the GlobalProtect Linux client writes the SAML
login page there and reports “User authentication failed” / stays on
“Retrieving configuration...” if the directory is missing. Complete the
login in the browser that opens, and raise the connect timeout if your SSO
takes longer.

The tray app menu also has **Clean up stale connection**, which kills a stale
`globalprotect` process and runs `globalprotect disconnect`.

## Development

```bash
# run the tray app without installing
python3 -m globalprotect_tray

# build the widget file
./build-widget.sh

# tests (headless Qt)
QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests -v

# regenerate the bundled PNG icons
QT_QPA_PLATFORM=offscreen python3 tools/generate_icons.py
```

Layout:

```
plasmoid/
  metadata.json            Plasma 6 applet metadata
  contents/config/         KConfigXT schema and config dialog model
  contents/ui/             main, compact and full QML representations
  contents/icons/          bundled PNG icons
globalprotect_tray/
  __main__.py              tray entry point and single-instance lock
  tray.py                  tray icon, menu, polling and action handling
  globalprotect.py         async QProcess wrapper and status parser
  settings.py              tray settings dialog
  config.py                JSON config load/save
  icons.py                 per-state icon resolution
  assets/                  bundled PNG icons for the tray app
tools/generate_icons.py
tests/test_core.py
```

## Troubleshooting

- **Widget does not appear** – check that it installed with
  `kpackagetool6 --type Plasma/Applet -l | grep globalprotect`, then restart
  Plasma (`systemctl --user restart plasma-plasmashell`) or log out and back in.
- **“Could not start 'globalprotect'” / command not found** – the client is
  not installed or not on `PATH` (`which globalprotect`). Plasma's environment
  must include it too.
- **Status shows “Unknown”** – `globalprotect show --status` produced no
  recognisable state, or exited non-zero. Run it in a terminal to compare the
  output.
- **Connect fails immediately** – enable terminal mode so authentication
  prompts are visible. Keep a hold flag in the terminal command
  (`konsole --hold -e`, `xterm -hold -e`) so the window does not close before
  you can read the error.
- **“Unable to establish a new GlobalProtect connection … already
  established” / connect hangs** – a stale `globalprotect connect` process is
  blocking the CLI. Wait for the connect timeout, press **Clean up stale
  connection** in the widget, or run
  `pkill -x globalprotect && globalprotect disconnect` in a terminal.
- **Stuck on “Retrieving configuration...” / “User authentication failed”** –
  make sure `~/GP_HTML` exists and is writable by your user (the apps create
  it for you). Then complete the Microsoft/SSO login in the browser that
  opens. If the login takes longer than the connect timeout, raise it in the
  widget settings.
- **Tray app: only one instance runs** – a lock file in the config directory
  prevents duplicate tray icons.

## License

MIT
