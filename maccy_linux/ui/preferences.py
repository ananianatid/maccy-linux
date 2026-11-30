"""Preferences window (port of the Settings panes)."""
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from .. import keybinding, paste  # noqa: E402
from ..i18n import _  # noqa: E402


class Preferences(Adw.ApplicationWindow):
    def __init__(self, app, settings, toggle_command):
        super().__init__(application=app, title=_("Preferences"))
        self.settings = settings
        self.toggle_command = toggle_command
        self.set_default_size(620, 680)
        self.set_hide_on_close(True)

        stack = Adw.ViewStack()
        for name, title, icon, page in (
            ("general", _("General"), "preferences-system-symbolic", self._general()),
            ("storage", _("Storage"), "drive-harddisk-symbolic", self._storage()),
            ("appearance", _("Appearance"), "applications-graphics-symbolic", self._appearance()),
            ("ignore", _("Ignore"), "action-unavailable-symbolic", self._ignore()),
            ("advanced", _("Advanced"), "applications-engineering-symbolic", self._advanced()),
        ):
            stack.add_titled_with_icon(page, name, title, icon)

        header = Adw.HeaderBar()
        header.set_title_widget(Adw.ViewSwitcher(stack=stack, policy=Adw.ViewSwitcherPolicy.WIDE))
        view = Adw.ToolbarView()
        view.add_top_bar(header)
        view.set_content(stack)
        self.set_content(view)

    # -- helpers ------------------------------------------------------------
    def _switch(self, key, title, subtitle=None):
        row = Adw.SwitchRow(title=title)
        if subtitle:
            row.set_subtitle(subtitle)
        row.set_active(self.settings[key])
        row.connect("notify::active", lambda r, _p: self.settings.__setitem__(key, r.get_active()))
        return row

    def _combo(self, key, title, choices):
        values = [value for value, _label in choices]
        row = Adw.ComboRow(title=title, model=Gtk.StringList.new([label for _v, label in choices]))
        current = self.settings[key]
        row.set_selected(values.index(current) if current in values else 0)
        row.connect("notify::selected", lambda r, _p: self.settings.__setitem__(key, values[r.get_selected()]))
        return row

    def _spin(self, key, title, low, high, step=1, subtitle=None):
        row = Adw.SpinRow.new_with_range(low, high, step)
        row.set_title(title)
        if subtitle:
            row.set_subtitle(subtitle)
        row.set_value(self.settings[key])
        row.connect("notify::value", lambda r, _p: self.settings.__setitem__(key, int(r.get_value())))
        return row

    @staticmethod
    def _group(title=None, description=None, *rows):
        group = Adw.PreferencesGroup()
        if title:
            group.set_title(title)
        if description:
            group.set_description(description)
        for row in rows:
            group.add(row)
        return group

    @staticmethod
    def _page(*groups):
        page = Adw.PreferencesPage()
        for group in groups:
            page.add(group)
        return page

    # -- pages --------------------------------------------------------------
    def _general(self):
        self.shortcut_row = Adw.ActionRow(title=_("Open shortcut"))
        set_button = Gtk.Button(label=_("Set Shift+Super+C"), valign=Gtk.Align.CENTER)
        set_button.connect("clicked", self._install_shortcut)
        remove_button = Gtk.Button(label=_("Remove"), valign=Gtk.Align.CENTER)
        remove_button.connect("clicked", self._remove_shortcut)
        self.shortcut_row.add_suffix(set_button)
        self.shortcut_row.add_suffix(remove_button)
        self._update_shortcut_row()

        paste_row = Adw.ActionRow(title=_("Automatic paste"))
        paste_row.set_subtitle(_("ydotool is ready") if paste.available()
                               else _("ydotool not found: items are only copied"))

        keys_row = Adw.ActionRow(title=_("Keyboard shortcuts in the popup"))
        keys_row.set_subtitle(_(
            "Enter: copy (and paste) · Ctrl+1…9: n-th item · Ctrl+letter: pinned item · "
            "Alt+P: pin · Alt+Delete: delete · Alt+Shift+↑/↓: move pin · "
            "Ctrl+Shift+Delete: clear · Ctrl+,: preferences · Esc: close"
        ))
        keys_row.set_subtitle_lines(0)

        return self._page(
            self._group(_("Global shortcut"),
                        _("Change it in GNOME Settings › Keyboard › Custom Shortcuts."),
                        self.shortcut_row),
            self._group(_("Behavior"),
                        _("Alt+Enter inverts automatic paste, Shift+Enter inverts formatting."),
                        self._switch("pasteByDefault", _("Paste automatically")),
                        self._switch("removeFormattingByDefault", _("Paste without formatting")),
                        self._switch("notifyOnCopy", _("Notify on copy")),
                        paste_row),
            self._group(None, None,
                        self._combo("searchMode", _("Search mode"), [
                            ("exact", _("Exact")), ("fuzzy", _("Fuzzy")),
                            ("regexp", _("Regex")), ("mixed", _("Mixed")),
                        ])),
            self._group(_("Keyboard"), None, keys_row),
        )

    def _storage(self):
        return self._page(
            self._group(_("Save"), None,
                        self._switch("storeText", _("Text")),
                        self._switch("storeImages", _("Images")),
                        self._switch("storeFiles", _("Files"))),
            self._group(_("History"), None,
                        self._spin("historySize", _("Size"), 1, 99999,
                                   subtitle=_("Number of items to keep in history.")),
                        self._combo("sortBy", _("Sort by"), [
                            ("lastCopiedAt", _("Last copied")),
                            ("firstCopiedAt", _("First copied")),
                            ("numberOfCopies", _("Number of copies")),
                        ])),
        )

    def _appearance(self):
        return self._page(
            self._group(_("Pins"), None,
                        self._combo("pinTo", _("Pin to"), [("top", _("Top")), ("bottom", _("Bottom"))])),
            self._group(None, None,
                        self._combo("highlightMatch", _("Highlight matches"), [
                            ("bold", _("Bold")), ("italic", _("Italic")),
                            ("underline", _("Underline")), ("color", _("Color")),
                        ]),
                        self._switch("showInStatusBar", _("Show icon in top bar"),
                                     _("Requires the AppIndicator extension (enabled on Ubuntu).")),
                        self._switch("showSearch", _("Show search field")),
                        self._switch("showFooter", _("Show footer")),
                        self._switch("showSpecialSymbols", _("Show special symbols")),
                        self._spin("imageMaxHeight", _("Image height"), 16, 512),
                        self._spin("windowWidth", _("Window width"), 250, 2000, 10),
                        self._spin("windowHeight", _("Window height"), 200, 2000, 10)),
        )

    def _ignore(self):
        return self._page(
            self._group(_("Capture"), None,
                        self._switch("ignoreEvents", _("Pause capturing")),
                        self._switch("ignoreOnlyNextEvent", _("Ignore only next copy"))),
            self._list_group("ignoreRegexp", _("Ignored text patterns"),
                             _("Copies whose text matches one of these regular expressions are not saved.")),
            self._list_group("ignoredMimeTypes", _("Ignored content types"),
                             _("Copies offering one of these MIME types are not saved "
                               "(password managers such as KeePassXC mark secrets with "
                               "x-kde-passwordManagerHint).")),
        )

    def _advanced(self):
        return self._page(
            self._group(None, None,
                        self._switch("clearOnQuit", _("Clear history on quit")),
                        self._switch("clearSystemClipboard", _("Clear system clipboard with history"))),
        )

    def _list_group(self, key, title, description):
        group = self._group(title, description)
        rows = []

        def rebuild():
            for row in rows:
                group.remove(row)
            rows.clear()
            for value in self.settings[key]:
                row = Adw.ActionRow(title=GLib.markup_escape_text(value))
                button = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER)
                button.add_css_class("flat")
                button.connect("clicked", lambda _b, v=value: remove(v))
                row.add_suffix(button)
                group.add(row)
                rows.append(row)
            entry = Adw.EntryRow(title=_("Add"))
            entry.set_show_apply_button(True)
            entry.connect("apply", lambda e: add(e.get_text().strip()))
            group.add(entry)
            rows.append(entry)

        def add(value):
            if value and value not in self.settings[key]:
                self.settings[key] = self.settings[key] + [value]
            rebuild()

        def remove(value):
            self.settings[key] = [v for v in self.settings[key] if v != value]
            rebuild()

        rebuild()
        return group

    # -- global shortcut ----------------------------------------------------
    def _update_shortcut_row(self):
        try:
            binding = keybinding.current_binding()
        except Exception:  # noqa: BLE001 - schema problems should not break prefs
            binding = None
        if binding:
            ok, key, mods = Gtk.accelerator_parse(binding)
            label = Gtk.accelerator_get_label(key, mods) if ok else binding
        else:
            label = _("Not set")
        self.shortcut_row.set_subtitle(label)

    def _install_shortcut(self, _button):
        keybinding.install(self.toggle_command)
        self._update_shortcut_row()

    def _remove_shortcut(self, _button):
        keybinding.uninstall()
        self._update_shortcut_row()

