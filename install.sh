#!/usr/bin/env bash
# Install GlobalProtect Tray for the current user.
#
# Usage:
#   ./install.sh              install the app and a launcher
#   ./install.sh --autostart  also start the tray at login
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
AUTOSTART=0
for arg in "$@"; do
    case "$arg" in
        --autostart) AUTOSTART=1 ;;
        -h|--help)
            sed -n '2,6p' "$0" | sed 's/^# \{0,1\}//'
            exit 0
            ;;
        *)
            echo "Unknown option: $arg" >&2
            exit 2
            ;;
    esac
done

if ! command -v globalprotect >/dev/null 2>&1; then
    echo "warning: 'globalprotect' is not on PATH; the tray will not connect until it is installed." >&2
fi

BIN_DIR="$HOME/.local/bin"
APP_DIR="$HOME/.local/share/applications"
DATA_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/globalprotect-tray"
VENV="$DATA_DIR/venv"
mkdir -p "$BIN_DIR" "$APP_DIR" "$DATA_DIR"

if command -v pipx >/dev/null 2>&1; then
    echo "Installing with pipx (using system PySide6)..."
    pipx install --system-site-packages --force "$ROOT"
else
    echo "pipx not found; creating a virtualenv in $VENV ..."
    python3 -m venv --system-site-packages "$VENV"
    "$VENV/bin/python" -m pip install --force-reinstall "$ROOT"

    cat > "$BIN_DIR/globalprotect-tray" <<EOF
#!/usr/bin/env bash
exec "$VENV/bin/python" -m globalprotect_tray "\$@"
EOF
    chmod +x "$BIN_DIR/globalprotect-tray"
    echo "Installed launcher: $BIN_DIR/globalprotect-tray"
fi

install -Dm644 "$ROOT/packaging/globalprotect-tray.desktop" \
    "$APP_DIR/globalprotect-tray.desktop"

if [ "$AUTOSTART" -eq 1 ]; then
    install -Dm644 "$ROOT/packaging/globalprotect-tray.desktop" \
        "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/globalprotect-tray.desktop"
    echo "Autostart entry installed."
fi

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APP_DIR" >/dev/null 2>&1 || true
fi

echo
echo "Done. Run 'globalprotect-tray' or launch 'GlobalProtect Tray' from the application menu."
case ":$PATH:" in
    *":$BIN_DIR:"*) ;;
    *) echo "Note: $BIN_DIR is not on PATH; add it or run the launcher by full path." ;;
esac
