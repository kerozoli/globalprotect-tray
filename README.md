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
- **Run connect in a terminal** – only needed for portals that prompt for a
  username/password; SAML/SSO works without it. The terminal command defaults
  to `konsole -e`. Adding `--hold` keeps the window open after the command,
  but the widget then only learns the result when you close it.
- **Stay disconnected** – run `globalprotect disconnect` automatically
  whenever the portal puts the client into on-demand mode, so the session
  starts disconnected instead of in standby.
- **Tray icons** – optional per-state PNG/SVG path with a file picker for
  `connected`, `disconnected`, `connecting`, `ondemand` and `error`; empty
  uses the bundled icon

When a status check reports an “already established … by the same user or
another user” error, or the status stays on `Connecting` / `Retrieving
configuration...`, the popup shows a **Clean up stale connection** / **Cancel
connection attempt** button that runs the same kill-and-disconnect reset. The
“already established” message can also be transient while another
`globalprotect` command (a status poll or a second connect) is running; the
widget does not disconnect automatically in that case. Refresh after a moment
and use the cleanup button only if the VPN is not working. Long status/error
text is shortened in the popup so it cannot break the layout; the full text is
available in the tooltip and logs.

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
  "disconnect_on_demand": false,
  "connect_in_terminal": false,
  "terminal_command": "konsole -e",
  "icons": {
    "connected": "",
    "disconnected": "",
    "connecting": "",
    "ondemand": "",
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
| `disconnect_on_demand` | Run `globalprotect disconnect` whenever on-demand standby is detected, so the session stays disconnected. |
| `connect_in_terminal` | Launch `connect` in a terminal. Needed only for username/password prompts; SAML/SSO works without it. |
| `terminal_command` | Terminal launcher used for the above, e.g. `konsole -e` or `xterm -e`. A `--hold`/`-hold` flag keeps the terminal open, but then the tray learns the result only when you close it. |
| `icons.*` | Per-state icon path. Empty means the bundled icon. |

## Dynamic icons

Both the widget and the tray app select the icon from the current state on
every status change:

- `connected`
- `disconnected`
- `connecting` (including `Retrieving configuration...` and `Authenticating`)
- `ondemand` (on-demand standby, reported as `OnDemand mode.`; idle, not an error)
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

## On-demand mode

Your portal can enforce on-demand mode. In this setup the policy lives in
`/opt/paloaltonetworks/globalprotect/pangps.xml`
(`<on-demand>yes</on-demand>`) and the enabled user service `gpa.service`
starts the GlobalProtect agent at login, which then reports
`GlobalProtect status: OnDemand mode.` — idle/standby, not an error.

To start in **Disconnected** instead, enable **Stay disconnected** in the
widget settings (or `disconnect_on_demand` in the tray config). The app then
runs `globalprotect disconnect` whenever on-demand is detected, once per
arming. The agent keeps running, so the widget/CLI still work and you can
connect manually.

If you never want the client active, disable the agent at login instead:

```bash
systemctl --user disable --now gpa.service
```

The CLI, widget and tray then cannot query or connect until you start the
service again (`systemctl --user start gpa.service`).

## Interactive authentication

Portals that use SAML/SSO need no terminal: the GlobalProtect client opens
your browser with the login page and the widget/tray show the pending state
until you finish. Enable **Run connect in a terminal** (widget) or
`connect_in_terminal` (tray app) only when the portal prompts for a
username/password that must be typed. The terminal command defaults to
`konsole -e`; adding `--hold` keeps the window visible after the command but
delays the result reaching the app until you close it.

Both the widget and the tray app create `~/GP_HTML` before connecting: the
GlobalProtect Linux client writes the SAML login page there and reports
“User authentication failed” / stays on “Retrieving configuration...” if the
directory is missing. Complete the login in the browser that opens, and raise
the connect timeout if your SSO takes longer.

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
- **Connect fails immediately** – the popup shows the command output. For a
  SAML portal, terminal mode is usually unnecessary and can be turned off;
  the browser login still works. If you keep it, `konsole -e` lets the app
  detect the result as soon as the command exits.
- **“Unable to establish a new GlobalProtect connection … already
  established”** – another `globalprotect` command is running, often
  transiently (a status poll overlapping a connect). The widget no longer
  disconnects automatically. Press **Refresh status** after a moment. If it
  persists and the VPN is not working, press **Clean up stale connection**, or
  run `pkill -x globalprotect && globalprotect disconnect` in a terminal.
- **Stuck on “Retrieving configuration...” / “User authentication failed”** –
  make sure `~/GP_HTML` exists and is writable by your user (the apps create
  it for you). Then complete the Microsoft/SSO login in the browser that
  opens. If the login takes longer than the connect timeout, raise it in the
  widget settings.
- **PC starts in OnDemand mode instead of Disconnected** – the portal policy
  pushes on-demand and `gpa.service` starts the agent at login. Enable
  **Stay disconnected** in the widget settings (or `disconnect_on_demand` in
  the tray config), or disable `gpa.service` if you do not need the client.
  See [On-demand mode](#on-demand-mode).
- **Tray app: only one instance runs** – a lock file in the config directory
  prevents duplicate tray icons.

## License

MIT
