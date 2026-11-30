#!/bin/sh
# Enable automatic paste (simulated Ctrl+V) through ydotool. Needs root.
#   sudo ./install-paste.sh
set -eu

if [ "$(id -u)" -ne 0 ]; then
    echo "Run with sudo: sudo $0"; exit 1
fi
USER_NAME="${SUDO_USER:?Run through sudo from your user account}"
USER_ID="$(id -u "$USER_NAME")"
USER_HOME="$(getent passwd "$USER_NAME" | cut -d: -f6)"

apt-get install -y ydotool

# Let members of the "input" group drive /dev/uinput.
cat > /etc/udev/rules.d/80-maccy-uinput.rules <<'RULE'
KERNEL=="uinput", GROUP="input", MODE="0660", OPTIONS+="static_node=uinput"
RULE
modprobe uinput || true
udevadm control --reload-rules
udevadm trigger --name-match=uinput || true
usermod -aG input "$USER_NAME"

UNIT_DIR="$USER_HOME/.config/systemd/user"
mkdir -p "$UNIT_DIR"
cat > "$UNIT_DIR/maccy-ydotoold.service" <<UNIT
[Unit]
Description=ydotool daemon for Maccy automatic paste
PartOf=graphical-session.target
After=graphical-session.target

[Service]
ExecStart=/usr/bin/ydotoold --socket-path=%t/.ydotool_socket --socket-own=$USER_ID:$(id -g "$USER_NAME")
Restart=on-failure
RestartSec=2

[Install]
WantedBy=graphical-session.target
UNIT
chown -R "$USER_NAME": "$USER_HOME/.config/systemd"

echo
echo "Done. Log out and back in (for the input group), then run:"
echo "  systemctl --user enable --now maccy-ydotoold.service"
