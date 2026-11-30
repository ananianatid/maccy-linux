#!/bin/sh
# Install Maccy for Linux for the current user (no root needed).
#   ./install.sh            install / update
#   ./install.sh --uninstall
set -eu

APP_ID=org.p0deje.MaccyLinux
SRC="$(cd "$(dirname "$0")" && pwd)"
LIB="${XDG_DATA_HOME:-$HOME/.local/share}/maccy-linux/app"
BIN="$HOME/.local/bin/maccy-linux"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
AUTOSTART="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"

if [ "${1:-}" = "--uninstall" ]; then
    "$BIN" --quit 2>/dev/null || true
    python3 -c "import sys; sys.path.insert(0, '$LIB'); from maccy_linux import keybinding; keybinding.uninstall()" 2>/dev/null || true
    rm -rf "$LIB" "$BIN" "$APPS/$APP_ID.desktop" "$AUTOSTART/$APP_ID.desktop"
    echo "Maccy removed (history kept in ${XDG_DATA_HOME:-$HOME/.local/share}/maccy-linux)."
    exit 0
fi

python3 - <<'PY' || { echo "Missing dependencies: sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1"; exit 1; }
import gi
gi.require_version("Gtk", "4.0"); gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw
PY

"$BIN" --quit 2>/dev/null || true

mkdir -p "$LIB" "$(dirname "$BIN")" "$APPS" "$AUTOSTART"
rm -rf "$LIB/maccy_linux"
cp -r "$SRC/maccy_linux" "$LIB/"
find "$LIB" -name __pycache__ -prune -exec rm -rf {} +

cat > "$BIN" <<SH
#!/bin/sh
export MACCY_LAUNCHER="$BIN"
export PYTHONPATH="$LIB\${PYTHONPATH:+:\$PYTHONPATH}"
exec python3 -m maccy_linux "\$@"
SH
chmod +x "$BIN"

sed "s|@BIN@|$BIN|g" "$SRC/data/$APP_ID.desktop" > "$APPS/$APP_ID.desktop"
sed "s|@BIN@|$BIN|g" "$SRC/data/$APP_ID.autostart.desktop" > "$AUTOSTART/$APP_ID.desktop"
update-desktop-database "$APPS" 2>/dev/null || true

"$BIN" --install-shortcut
setsid "$BIN" >/dev/null 2>&1 < /dev/null &

echo "Maccy installed and running. Press Shift+Super+C to open it."
command -v ydotool >/dev/null 2>&1 || echo "For automatic paste, run: sudo $SRC/install-paste.sh"
