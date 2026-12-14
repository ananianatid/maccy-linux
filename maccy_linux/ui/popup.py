"""History popup: search field, item list, footer (port of ContentView)."""
import datetime

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk, Pango  # noqa: E402

from ..i18n import _  # noqa: E402
from ..search import search  # noqa: E402

DISPLAY_LIMIT = 300  # characters of a title rendered in a row
QUICK_KEYS = 9
SPECIAL_SYMBOLS = {"\n": "⏎", "\r": "⏎", "\t": "⇥"}

CSS = b"""
window.maccy-popup { border-radius: 12px; }
.maccy-popup .shortcut { opacity: 0.55; font-feature-settings: "tnum"; }
.maccy-popup .match-color { color: @accent_color; }
.maccy-popup row { padding: 2px 6px; }
.maccy-popup .footer button { padding: 2px 8px; }
"""

HIGHLIGHT = {
    "bold": ("<b>", "</b>"),
    "italic": ("<i>", "</i>"),
    "underline": ("<u>", "</u>"),
    "color": ("<span foreground='#3584e4' weight='bold'>", "</span>"),
}


def _modifiers_label(key):
    return f"Ctrl+{key.upper() if key.isalpha() else key}"


class ItemRow(Gtk.ListBoxRow):
    def __init__(self, item, markup, shortcut, texture, image_height):
        super().__init__()
        self.item = item
        box = Gtk.Box(spacing=8, margin_top=3, margin_bottom=3, margin_start=4, margin_end=4)
        if texture is not None:
            picture = Gtk.Picture.new_for_paintable(texture)
            picture.set_can_shrink(True)
            picture.set_content_fit(Gtk.ContentFit.CONTAIN)
            width, height = texture.get_width(), texture.get_height()
            h = min(image_height, height)
            picture.set_size_request(max(1, int(width * h / max(height, 1))) if h else 1, h)
            picture.set_halign(Gtk.Align.START)
            box.append(picture)
        if markup or texture is None:
            label = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END)
            label.set_single_line_mode(True)
            label.set_markup(markup or "")
            box.append(label)
        else:
            box.append(Gtk.Box(hexpand=True))
        if item.pin:
            box.append(Gtk.Image.new_from_icon_name("view-pin-symbolic"))
        if shortcut:
            hint = Gtk.Label(label=shortcut)
            hint.add_css_class("shortcut")
            hint.add_css_class("caption")
            box.append(hint)
        self.set_child(box)
        self.set_tooltip_text(_tooltip(item, shortcut))


def _tooltip(item, shortcut):
    fmt = "%x %X"
    lines = []
    if item.title:
        lines.append(item.title[:2000] + ("…" if len(item.title) > 2000 else ""))
        lines.append("")
    elif item.image is not None:
        lines += [_("Image"), ""]
    lines.append(_("Copied %d times") % item.number_of_copies)
    lines.append(_("First copied: %s") % datetime.datetime.fromtimestamp(item.first_copied_at).strftime(fmt))
    lines.append(_("Last copied: %s") % datetime.datetime.fromtimestamp(item.last_copied_at).strftime(fmt))
    if shortcut:
        lines.append(_("Shortcut: %s") % shortcut)
    return "\n".join(lines)


class Popup(Adw.ApplicationWindow):
    def __init__(self, app, history, settings, on_select):
        super().__init__(application=app, title="Maccy")
        self.history = history
        self.settings = settings
        self.on_select = on_select
        self.modal_open = False
        self._textures = {}
        self._rows = []

        self.add_css_class("maccy-popup")
        self.set_decorated(False)
        self.set_resizable(True)
        self.set_hide_on_close(True)
        self.set_default_size(settings["windowWidth"], settings["windowHeight"])

        provider = Gtk.CssProvider()
        provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)

        self.search = Gtk.SearchEntry(placeholder_text=_("Search…"), margin_top=8,
                                      margin_start=8, margin_end=8, margin_bottom=4)
        self.search.set_search_delay(60)
        self.search.connect("search-changed", self._on_search_changed)
        root.append(self.search)

        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.BROWSE)
        self.list.add_css_class("navigation-sidebar")
        self.list.set_activate_on_single_click(True)
        self.list.connect("row-activated", lambda _l, row: self.select(row.item, Gdk.ModifierType(0)))
        self.placeholder = Gtk.Label(margin_top=24, margin_bottom=24)
        self.placeholder.add_css_class("dim-label")
        self.list.set_placeholder(self.placeholder)
        self.scroller = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.scroller.set_child(self.list)
        root.append(self.scroller)

        self.footer = Gtk.Box(spacing=4, margin_start=6, margin_end=6, margin_top=2, margin_bottom=6)
        self.footer.add_css_class("footer")
        for label, action in ((_("Clear"), "app.clear"), (_("Preferences"), "app.preferences")):
            button = Gtk.Button(label=label, action_name=action)
            button.add_css_class("flat")
            self.footer.append(button)
        self.footer.append(Gtk.Box(hexpand=True))
        quit_button = Gtk.Button(label=_("Quit"), action_name="app.quit")
        quit_button.add_css_class("flat")
        self.footer.append(quit_button)
        root.append(self.footer)
        self.set_content(root)

        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._on_key)
        self.add_controller(keys)

        self.connect("notify::is-active", self._on_active_changed)
        history.connect(self._on_history_changed)
        settings.connect(self._on_setting_changed)
        self._apply_visibility()

    # -- visibility ---------------------------------------------------------
    def toggle(self):
        if self.get_visible() and self.is_active():
            self.close_popup()
        else:
            self.open_popup()

    def open_popup(self):
        self.search.set_text("")
        self.refresh()
        self.present()
        self.search.grab_focus()
        GLib.idle_add(self._select_first)

    def close_popup(self):
        if self.get_visible():
            self.set_visible(False)

    def _on_active_changed(self, *_args):
        if not self.is_active() and not self.modal_open and self.get_visible():
            GLib.timeout_add(80, self._close_if_inactive)

    def _close_if_inactive(self):
        if not self.is_active() and not self.modal_open:
            self.close_popup()
        return GLib.SOURCE_REMOVE

    # -- content ------------------------------------------------------------
    def _on_history_changed(self):
        if self.get_visible():
            selected = self.selected_item()
            self.refresh(keep=selected)

    def _on_setting_changed(self, key, _value):
        if key in ("showSearch", "showFooter"):
            self._apply_visibility()
        elif key in ("windowWidth", "windowHeight"):
            self.set_default_size(self.settings["windowWidth"], self.settings["windowHeight"])
        if key in ("searchMode", "pinTo", "sortBy", "highlightMatch", "showSpecialSymbols",
                   "imageMaxHeight") and self.get_visible():
            self.refresh(keep=self.selected_item())

    def _apply_visibility(self):
        self.footer.set_visible(self.settings["showFooter"])
        # Like Maccy's "during search" visibility: hidden until the user types.
        self.search.set_visible(self.settings["showSearch"] or bool(self.search.get_text()))

    def _on_search_changed(self, *_args):
        self._apply_visibility()
        self.refresh()

    def refresh(self, keep=None):
        query = self.search.get_text()
        ordered = self.history.sorted()
        results = search(query, ordered, self.settings["searchMode"])
        if self.settings["searchMode"] in ("fuzzy", "mixed") and query:
            pinned = [r for r in results if r.item.pin]
            unpinned = [r for r in results if not r.item.pin]
            results = (unpinned + pinned) if self.settings["pinTo"] == "bottom" else (pinned + unpinned)

        self.list.remove_all()
        self._rows = []
        quick = 0
        image_height = self.settings["imageMaxHeight"]
        for result in results:
            item = result.item
            if item.pin:
                shortcut = _modifiers_label(item.pin)
            elif quick < QUICK_KEYS:
                quick += 1
                shortcut = f"Ctrl+{quick}"
            else:
                shortcut = None
            row = ItemRow(item, self._markup(item.title, result.ranges), shortcut,
                          self._texture(item), image_height)
            row.quick_index = quick if (not item.pin and shortcut) else None
            self.list.append(row)
            self._rows.append(row)

        self.placeholder.set_text(_("No matches") if query else _("No items yet. Copy something!"))
        target = next((r for r in self._rows if r.item is keep), None) if keep else None
        if target is not None:
            self.list.select_row(target)
        else:
            self._select_first()

    def _texture(self, item):
        data = item.image
        if data is None:
            return None
        key = id(item)
        if key not in self._textures:
            try:
                self._textures[key] = Gdk.Texture.new_from_bytes(GLib.Bytes.new(data))
            except GLib.Error:
                self._textures[key] = None
        return self._textures[key]

    def _markup(self, title, ranges):
        if not title:
            return ""
        shown = title[:DISPLAY_LIMIT]
        if self.settings["showSpecialSymbols"]:
            shown = "".join(SPECIAL_SYMBOLS.get(c, c) for c in shown)
            stripped = shown.lstrip(" ")
            shown = "·" * (len(shown) - len(stripped)) + stripped
            stripped = shown.rstrip(" ")
            shown = stripped + "·" * (len(shown) - len(stripped))
        else:
            shown = "".join(" " if c in SPECIAL_SYMBOLS else c for c in shown)
        open_tag, close_tag = HIGHLIGHT.get(self.settings["highlightMatch"], HIGHLIGHT["bold"])
        out, pos = [], 0
        for start, end in ranges:
            start, end = min(start, len(shown)), min(end, len(shown))
            if start < pos or start >= end:
                continue
            out.append(GLib.markup_escape_text(shown[pos:start]))
            out.append(open_tag + GLib.markup_escape_text(shown[start:end]) + close_tag)
            pos = end
        out.append(GLib.markup_escape_text(shown[pos:]))
        return "".join(out)

    # -- selection ----------------------------------------------------------
    def _select_first(self):
        if self._rows:
            self.list.select_row(self._rows[0])
            self._scroll_to(self._rows[0])
        return GLib.SOURCE_REMOVE

    def selected_item(self):
        row = self.list.get_selected_row()
        return row.item if row is not None else None

    def _move(self, delta):
        if not self._rows:
            return
        row = self.list.get_selected_row()
        index = self._rows.index(row) if row in self._rows else -1
        index = max(0, min(len(self._rows) - 1, index + delta))
        self.list.select_row(self._rows[index])
        self._scroll_to(self._rows[index])

    def _scroll_to(self, row):
        adj = self.scroller.get_vadjustment()
        ok, rect = row.compute_bounds(self.list)
        if not ok:
            return
        top, bottom = rect.get_y(), rect.get_y() + rect.get_height()
        if top < adj.get_value():
            adj.set_value(top)
        elif bottom > adj.get_value() + adj.get_page_size():
            adj.set_value(bottom - adj.get_page_size())

    def activate_selected(self, state):
        item = self.selected_item()
        if item is not None:
            self.select(item, state)

    def select(self, item, state):
        alt = bool(state & Gdk.ModifierType.ALT_MASK)
        shift = bool(state & Gdk.ModifierType.SHIFT_MASK)
        paste = self.settings["pasteByDefault"] != alt
        plain = self.settings["removeFormattingByDefault"] != shift
        self.close_popup()
        self.on_select(item, paste_item=paste, plain=plain)

    # -- keyboard -----------------------------------------------------------
    def _on_key(self, _controller, keyval, keycode, state):
        state &= Gtk.accelerator_get_default_mod_mask()
        ctrl = bool(state & Gdk.ModifierType.CONTROL_MASK)
        alt = bool(state & Gdk.ModifierType.ALT_MASK)
        shift = bool(state & Gdk.ModifierType.SHIFT_MASK)
        name = Gdk.keyval_name(keyval) or ""

        if keyval == Gdk.KEY_Escape:
            self.close_popup()
            return True
        if keyval in (Gdk.KEY_Up, Gdk.KEY_KP_Up) and not (alt and shift):
            self._move(-1)
            return True
        if keyval in (Gdk.KEY_Down, Gdk.KEY_KP_Down) and not (alt and shift):
            self._move(1)
            return True
        if keyval == Gdk.KEY_Page_Up:
            self._move(-10)
            return True
        if keyval == Gdk.KEY_Page_Down:
            self._move(10)
            return True
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_ISO_Enter):
            self.activate_selected(state)
            return True

        if alt and shift and keyval in (Gdk.KEY_Up, Gdk.KEY_Down):
            item = self.selected_item()
            if item is not None and item.pin:
                self.history.move_pin(item, -1 if keyval == Gdk.KEY_Up else 1)
            return True
        if alt and not ctrl and name.lower() == "p":
            item = self.selected_item()
            if item is not None:
                self.history.toggle_pin(item)
            return True
        if alt and not ctrl and keyval in (Gdk.KEY_Delete, Gdk.KEY_BackSpace, Gdk.KEY_KP_Delete):
            row = self.list.get_selected_row()
            if row is not None:
                index = self._rows.index(row)
                self.history.delete(row.item)
                if self._rows:
                    self.list.select_row(self._rows[min(index, len(self._rows) - 1)])
            return True

        if ctrl and shift and keyval in (Gdk.KEY_Delete, Gdk.KEY_KP_Delete):
            self.get_application().activate_action("clear-all" if alt else "clear", None)
            return True
        if ctrl and not alt:
            if keyval == Gdk.KEY_comma:
                self.get_application().activate_action("preferences", None)
                return True
            if keyval in (Gdk.KEY_q, Gdk.KEY_Q):
                self.get_application().activate_action("quit", None)
                return True
            digit = _digit(keyval, keycode)
            if digit:
                row = next((r for r in self._rows if r.quick_index == digit), None)
                if row is not None:
                    self.select(row.item, state & ~Gdk.ModifierType.CONTROL_MASK)
                return True
            char = Gdk.keyval_to_unicode(Gdk.keyval_to_lower(keyval))
            if char:
                item = self.history.by_pin(chr(char))
                if item is not None:
                    self.select(item, state & ~Gdk.ModifierType.CONTROL_MASK)
                    return True

        if not self.search.get_visible() and not (ctrl or alt):
            char = Gdk.keyval_to_unicode(keyval)
            if char and chr(char).isprintable():
                self.search.set_visible(True)
                self.search.grab_focus()
                self.search.set_text(chr(char))
                self.search.set_position(-1)
                return True
        return False


def _digit(keyval, keycode):
    """1-9 for keys of the digit row, whatever the layout (AZERTY needs Shift)."""
    for base in (Gdk.KEY_1, Gdk.KEY_KP_1):
        if base <= keyval < base + 9:
            return keyval - base + 1
    for level_state in (Gdk.ModifierType(0), Gdk.ModifierType.SHIFT_MASK):
        found, value, *_ = Gdk.Display.get_default().translate_key(keycode, level_state, 0)
        if found and Gdk.KEY_1 <= value < Gdk.KEY_1 + 9:
            return value - Gdk.KEY_1 + 1
    return 0
