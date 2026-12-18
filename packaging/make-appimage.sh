#!/usr/bin/env bash
# Turns PyInstaller's dist/TuffLauncher/ folder into an AppImage:
# a single file Linux users can download, mark as runnable, and start.
#
# Run from the project folder after `pyinstaller TuffLauncher.spec`.
set -euo pipefail

ARCH="$(uname -m)"                 # x86_64 or aarch64
APPDIR="build/AppDir"
OUTPUT="TuffLauncher-Linux-${ARCH}.AppImage"

# An AppImage is built from an "AppDir": the program, plus a .desktop file,
# an icon, and an AppRun script that starts it.
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin"
cp -r dist/TuffLauncher/. "$APPDIR/usr/bin/"
cp ui/tufflogo.png "$APPDIR/tufflauncher.png"

cat > "$APPDIR/tufflauncher.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=TuffLauncher
Comment=A Minecraft launcher
Exec=TuffLauncher
Icon=tufflauncher
Categories=Game;
EOF

cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/bin/TuffLauncher" "$@"
EOF
chmod +x "$APPDIR/AppRun"

# appimagetool packs the AppDir. --appimage-extract-and-run lets it work
# on build machines without FUSE.
curl -sSL -o build/appimagetool \
  "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-${ARCH}.AppImage"
chmod +x build/appimagetool
ARCH="$ARCH" build/appimagetool --appimage-extract-and-run "$APPDIR" "$OUTPUT"

echo "Built $OUTPUT"
