"""Register a GNOME custom keyboard shortcut that toggles the popup."""
from gi.repository import Gio

MEDIA_KEYS = "org.gnome.settings-daemon.plugins.media-keys"
CUSTOM = MEDIA_KEYS + ".custom-keybinding"
BASE = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/"
PATH = BASE + "maccy-linux/"
DEFAULT_BINDING = "<Shift><Super>c"


def _schema_exists(schema):
    source = Gio.SettingsSchemaSource.get_default()
    return source is not None and source.lookup(schema, True) is not None


def current_binding():
    if not _schema_exists(CUSTOM):
        return None
    paths = Gio.Settings.new(MEDIA_KEYS).get_strv("custom-keybindings")
    if PATH not in paths:
        return None
    return Gio.Settings.new_with_path(CUSTOM, PATH).get_string("binding") or None


def install(command, binding=DEFAULT_BINDING):
    if not _schema_exists(CUSTOM):
        raise RuntimeError("GNOME settings daemon schemas not found")
    media = Gio.Settings.new(MEDIA_KEYS)
    paths = media.get_strv("custom-keybindings")
    if PATH not in paths:
        media.set_strv("custom-keybindings", paths + [PATH])
    custom = Gio.Settings.new_with_path(CUSTOM, PATH)
    custom.set_string("name", "Maccy")
    custom.set_string("command", command)
    custom.set_string("binding", binding)
    Gio.Settings.sync()


def uninstall():
    if not _schema_exists(CUSTOM):
        return
    media = Gio.Settings.new(MEDIA_KEYS)
    media.set_strv("custom-keybindings", [p for p in media.get_strv("custom-keybindings") if p != PATH])
    custom = Gio.Settings.new_with_path(CUSTOM, PATH)
    for key in ("name", "command", "binding"):
        custom.reset(key)
    Gio.Settings.sync()
