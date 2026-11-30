"""Simulated Ctrl+V through ydotool (uinput), the only option on GNOME Wayland."""
import os
import shutil

from gi.repository import Gio, GLib

KEY_LEFTCTRL = 29
KEY_V = 47
PASTE_DELAY_MS = 250  # let focus return to the previous window


def socket_path():
    runtime = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    return os.environ.get("YDOTOOL_SOCKET") or os.path.join(runtime, ".ydotool_socket")


def available():
    return shutil.which("ydotool") is not None and os.path.exists(socket_path())


def paste(on_error=None):
    def run():
        launcher = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.STDERR_SILENCE)
        launcher.setenv("YDOTOOL_SOCKET", socket_path(), True)
        try:
            launcher.spawnv([
                "ydotool", "key",
                f"{KEY_LEFTCTRL}:1", f"{KEY_V}:1", f"{KEY_V}:0", f"{KEY_LEFTCTRL}:0",
            ])
        except GLib.Error as err:
            if on_error:
                on_error(err.message)
        return GLib.SOURCE_REMOVE

    GLib.timeout_add(PASTE_DELAY_MS, run)
