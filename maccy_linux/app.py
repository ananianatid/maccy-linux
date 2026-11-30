"""Application entry: single instance, actions, wiring."""
import logging
import os
import shlex
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib  # noqa: E402

from . import APP_ID, keybinding, paste  # noqa: E402
from .clipboard import ClipboardWatcher  # noqa: E402
from .history import History  # noqa: E402
from .i18n import _  # noqa: E402
from .settings import Settings  # noqa: E402
from .storage import Storage  # noqa: E402

log = logging.getLogger(__name__)


def toggle_command():
    launcher = os.environ.get("MACCY_LAUNCHER")
    if launcher:
        return f"{shlex.quote(launcher)} --toggle"
    argv0 = sys.argv[0]
    if argv0.endswith("__main__.py") or not argv0:
        return f"{shlex.quote(sys.executable)} -m maccy_linux --toggle"
    return f"{shlex.quote(argv0)} --toggle"


class MaccyApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.popup = None
        self.tray = None
        self.preferences = None
        self._warned_paste = False
        options = (
            ("toggle", "t", _("Show or hide the history popup")),
            ("show", "s", _("Show the history popup")),
            ("preferences", "p", _("Open preferences")),
            ("clear", 0, _("Clear history")),
            ("quit", "q", _("Quit the running instance")),
            ("install-shortcut", 0, _("Bind Shift+Super+C in GNOME and exit")),
        )
        for name, short, desc in options:
            self.add_main_option(name, ord(short) if short else 0, GLib.OptionFlags.NONE,
                                 GLib.OptionArg.NONE, desc, None)

    def do_handle_local_options(self, options):
        if options.contains("install-shortcut"):
            keybinding.install(toggle_command())
            print("Shortcut Shift+Super+C installed")
            return 0
        return -1

    def do_startup(self):
        Adw.Application.do_startup(self)
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.DEFAULT)
        self.settings = Settings()
        self.storage = Storage()
        self.history = History(self.storage, self.settings)
        self.settings.connect(self._on_setting_changed)
        self.watcher = ClipboardWatcher(self.history, self.settings)
        self.history.connect(self._on_history_changed)
        self._last_count = len(self.history.items)

        from .ui.popup import Popup
        self.popup = Popup(self, self.history, self.settings, self._on_select)

        for name, callback in (
            ("toggle", lambda *_: self.popup.toggle()),
            ("show", lambda *_: self.popup.open_popup()),
            ("preferences", lambda *_: self.show_preferences()),
            ("clear", lambda *_: self._confirm_clear(all_items=False)),
            ("clear-all", lambda *_: self._confirm_clear(all_items=True)),
            ("quit", lambda *_: self.quit()),
        ):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", callback)
            self.add_action(action)
        self.set_accels_for_action("app.quit", ["<Control>q"])
        self._update_tray()
        self.hold()  # keep running in the background without windows

    def do_command_line(self, command_line):
        options = command_line.get_options_dict()
        if options.contains("quit"):
            self.quit()
        elif options.contains("clear"):
            self.history.clear()
        elif options.contains("preferences"):
            self.show_preferences()
        elif options.contains("toggle"):
            self.popup.toggle()
        elif options.contains("show"):
            self.popup.open_popup()
        return 0

    def do_shutdown(self):
        if self.tray is not None:
            self.tray.destroy()
        if getattr(self, "settings", None) is not None and self.settings["clearOnQuit"]:
            self.history.clear()
        if getattr(self, "storage", None) is not None:
            self.storage.close()
        Adw.Application.do_shutdown(self)

    # -- actions ------------------------------------------------------------
    def show_preferences(self):
        self.popup.close_popup()
        if self.preferences is None:
            from .ui.preferences import Preferences
            self.preferences = Preferences(self, self.settings, toggle_command())
        self.preferences.present()

    def _confirm_clear(self, all_items):
        dialog = Adw.AlertDialog(
            heading=_("Clear history?"),
            body=_("This removes every item, including pinned ones.") if all_items
            else _("Pinned items are kept."),
        )
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("clear", _("Clear all") if all_items else _("Clear"))
        dialog.set_response_appearance("clear", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response("cancel")
        self.popup.modal_open = True

        def on_response(_dialog, response):
            self.popup.modal_open = False
            if response == "clear":
                self.history.clear_all() if all_items else self.history.clear()
                if self.settings["clearSystemClipboard"]:
                    self.watcher.clear()
                self.popup.close_popup()
            else:
                self.popup.search.grab_focus()

        dialog.connect("response", on_response)
        if not self.popup.get_visible():
            self.popup.open_popup()
        dialog.present(self.popup)

    def _on_select(self, item, paste_item, plain):
        self.watcher.copy(item, plain=plain)
        self.history.bump(item)
        if not paste_item:
            return
        if paste.available():
            paste.paste(on_error=lambda msg: log.warning("ydotool failed: %s", msg))
        elif not self._warned_paste:
            self._warned_paste = True
            self._notify(_("Automatic paste unavailable"),
                         _("The item was copied. Install ydotool (see install.sh) to paste automatically."))

    def _on_history_changed(self):
        count = len(self.history.items)
        if self.settings["notifyOnCopy"] and count > self._last_count:
            newest = max(self.history.items, key=lambda i: i.last_copied_at)
            self._notify(_("Copied"), (newest.title or _("Image"))[:200])
        self._last_count = count

    def _on_setting_changed(self, key, value):
        if key == "historySize":
            self.history.limit_size(value)
        elif key == "showInStatusBar":
            self._update_tray()

    def _update_tray(self):
        if self.settings["showInStatusBar"] and self.tray is None:
            from .tray import TrayIcon
            try:
                self.tray = TrayIcon(self, self.history, self.settings, self._copy_from_tray)
            except GLib.Error as err:
                log.warning("Top bar icon unavailable: %s", err.message)
        elif not self.settings["showInStatusBar"] and self.tray is not None:
            self.tray.destroy()
            self.tray = None

    def _copy_from_tray(self, item):
        self._on_select(item, paste_item=False, plain=self.settings["removeFormattingByDefault"])

    def _notify(self, title, body):
        notification = Gio.Notification.new(title)
        notification.set_body(body)
        self.send_notification(None, notification)


def main(argv):
    logging.basicConfig(level=logging.INFO if "--verbose" in argv else logging.WARNING)
    argv = [a for a in argv if a != "--verbose"]
    return MaccyApp().run(argv)
