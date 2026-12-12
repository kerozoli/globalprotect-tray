#!/usr/bin/env bash
# Build the installable Plasma widget file: dist/globalprotect-tray.plasmoid
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DIST="$ROOT/dist"
OUT="$DIST/globalprotect-tray.plasmoid"

mkdir -p "$DIST"
python3 - "$ROOT/plasmoid" "$OUT" <<'PY'
import os
import sys
import zipfile

source, target = sys.argv[1], sys.argv[2]
with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
    for directory, _dirs, files in os.walk(source):
        for name in sorted(files):
            path = os.path.join(directory, name)
            archive.write(path, os.path.relpath(path, source))
PY

echo "Built: $OUT"
echo "Install it from System Settings > Widgets > Install Widget from Local File,"
echo "or run: kpackagetool6 --type Plasma/Applet --install \"$OUT\""
