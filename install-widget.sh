#!/usr/bin/env bash
# Build and install the Plasma widget for the current user.
#
# Usage:
#   ./install-widget.sh            build and install/upgrade the widget
#   ./install-widget.sh --pack     only build dist/globalprotect-tray.plasmoid
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLUGIN_ID="org.kde.plasma.globalprotect"
PACKAGE_TYPE="Plasma/Applet"
PLASMOID="$ROOT/dist/globalprotect-tray.plasmoid"

for arg in "$@"; do
    case "$arg" in
        --pack)
            "$ROOT/build-widget.sh"
            exit 0
            ;;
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

if ! command -v kpackagetool6 >/dev/null 2>&1; then
    echo "kpackagetool6 was not found. Install the KDE Plasma development tools first." >&2
    exit 1
fi

"$ROOT/build-widget.sh"

if LC_ALL=C kpackagetool6 -t "$PACKAGE_TYPE" -l 2>/dev/null | grep -qx "$PLUGIN_ID"; then
    echo "Upgrading $PLUGIN_ID ..."
    LC_ALL=C kpackagetool6 -t "$PACKAGE_TYPE" -u "$PLASMOID"
else
    echo "Installing $PLUGIN_ID ..."
    LC_ALL=C kpackagetool6 -t "$PACKAGE_TYPE" -i "$PLASMOID"
fi

echo
echo "Installed. Right-click your panel or desktop, choose 'Add Widgets…',"
echo "search for 'GlobalProtect' and add it."
echo "You can also install the local file manually: $PLASMOID"
