"""Top bar icon through StatusNotifierItem + DBusMenu.

GTK4 has no tray API; Ubuntu's AppIndicator extension (enabled by default)
displays StatusNotifierItems, so the protocol is implemented here with GDBus.
"""
import logging
from pathlib import Path

import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, Gio, GLib  # noqa: E402

from .i18n import _  # noqa: E402

log = logging.getLogger(__name__)

ITEM_PATH = "/StatusNotifierItem"
MENU_PATH = "/MenuBar"
WATCHER = "org.kde.StatusNotifierWatcher"
RECENT_ITEMS = 10
LABEL_LENGTH = 50
ICON = Path(__file__).parent / "resources" / "tray-light.png"

SNI_XML = """
<node><interface name="org.kde.StatusNotifierItem">
  <property name="Category" type="s" access="read"/>
  <property name="Id" type="s" access="read"/>
  <property name="Title" type="s" access="read"/>
  <property name="Status" type="s" access="read"/>
  <property name="WindowId" type="i" access="read"/>
  <property name="IconName" type="s" access="read"/>
  <property name="IconPixmap" type="a(iiay)" access="read"/>
  <property name="AttentionIconName" type="s" access="read"/>
  <property name="ToolTip" type="(sa(iiay)ss)" access="read"/>
  <property name="ItemIsMenu" type="b" access="read"/>
  <property name="Menu" type="o" access="read"/>
  <method name="ContextMenu"><arg name="x" type="i" direction="in"/><arg name="y" type="i" direction="in"/></method>
  <method name="Activate"><arg name="x" type="i" direction="in"/><arg name="y" type="i" direction="in"/></method>
  <method name="SecondaryActivate"><arg name="x" type="i" direction="in"/><arg name="y" type="i" direction="in"/></method>
  <method name="Scroll"><arg name="delta" type="i" direction="in"/><arg name="orientation" type="s" direction="in"/></method>
  <signal name="NewIcon"/><signal name="NewToolTip"/><signal name="NewStatus"><arg type="s"/></signal>
</interface></node>
"""

MENU_XML = """
<node><interface name="com.canonical.dbusmenu">
  <property name="Version" type="u" access="read"/>
  <property name="TextDirection" type="s" access="read"/>
  <property name="Status" type="s" access="read"/>
  <property name="IconThemePath" type="as" access="read"/>
  <method name="GetLayout">
    <arg type="i" name="parentId" direction="in"/><arg type="i" name="recursionDepth" direction="in"/>
    <arg type="as" name="propertyNames" direction="in"/>
    <arg type="u" name="revision" direction="out"/><arg type="(ia{sv}av)" name="layout" direction="out"/>
  </method>
  <method name="GetGroupProperties">
    <arg type="ai" name="ids" direction="in"/><arg type="as" name="propertyNames" direction="in"/>
    <arg type="a(ia{sv})" name="properties" direction="out"/>
  </method>
  <method name="GetProperty">
    <arg type="i" name="id" direction="in"/><arg type="s" name="name" direction="in"/>
    <arg type="v" name="value" direction="out"/>
  </method>
  <method name="Event">
    <arg type="i" name="id" direction="in"/><arg type="s" name="eventId" direction="in"/>
    <arg type="v" name="data" direction="in"/><arg type="u" name="timestamp" direction="in"/>
  </method>
  <method name="EventGroup">
    <arg type="a(isvu)" name="events" direction="in"/><arg type="ai" name="idErrors" direction="out"/>
  </method>
  <method name="AboutToShow">
    <arg type="i" name="id" direction="in"/><arg type="b" name="needUpdate" direction="out"/>
  </method>
  <method name="AboutToShowGroup">
    <arg type="ai" name="ids" direction="in"/>
    <arg type="ai" name="updatesNeeded" direction="out"/><arg type="ai" name="idErrors" direction="out"/>
  </method>
  <signal name="ItemsPropertiesUpdated">
    <arg type="a(ia{sv})" name="updatedProps"/><arg type="a(ias)" name="removedProps"/>
  </signal>
  <signal name="LayoutUpdated"><arg type="u" name="revision"/><arg type="i" name="parent"/></signal>
  <signal name="ItemActivationRequested"><arg type="i" name="id"/><arg type="u" name="timestamp"/></signal>
</interface></node>
"""


def _icon_pixmap():
    try:
        pixbuf = GdkPixbuf.Pixbuf.new_from_file(str(ICON))
    except GLib.Error:
        return []
    if not pixbuf.get_has_alpha():
        pixbuf = pixbuf.add_alpha(False, 0, 0, 0)
    width, height, stride = pixbuf.get_width(), pixbuf.get_height(), pixbuf.get_rowstride()
    pixels = pixbuf.get_pixels()
    argb = bytearray()
    for y in range(height):
        row = pixels[y * stride: y * stride + width * 4]
        for x in range(0, width * 4, 4):
            r, g, b, a = row[x:x + 4]
            argb += bytes((a, r, g, b))  # network byte order ARGB32
    return [(width, height, bytes(argb))]


def _label(text):
    text = " ".join(text.split())
    if len(text) > LABEL_LENGTH:
        text = text[:LABEL_LENGTH - 1] + "…"
    return text.replace("_", "__")  # "_" is a mnemonic marker in dbusmenu


class TrayIcon:
    def __init__(self, app, history, settings, on_copy):
        self.app = app
        self.history = history
        self.settings = settings
        self.on_copy = on_copy
        self.connection = app.get_dbus_connection()
        self.bus_name = app.get_application_id()
        self.revision = 1
        self.entries = {}  # id -> (properties dict, callback)
        self._pixmap = _icon_pixmap()
        self._registrations = []
        self._watch = None

        sni = Gio.DBusNodeInfo.new_for_xml(SNI_XML).interfaces[0]
        menu = Gio.DBusNodeInfo.new_for_xml(MENU_XML).interfaces[0]
        self._registrations.append(self.connection.register_object(
            ITEM_PATH, sni, self._sni_call, self._sni_property, None))
        self._registrations.append(self.connection.register_object(
            MENU_PATH, menu, self._menu_call, self._menu_property, None))

        self._rebuild()
        history.connect(self._on_changed)
        settings.connect(lambda key, _v: key == "ignoreEvents" and self._on_changed())
        self._watch = Gio.bus_watch_name_on_connection(
            self.connection, WATCHER, Gio.BusNameWatcherFlags.NONE, self._register, None)

    def destroy(self):
        if self._watch is not None:
            Gio.bus_unwatch_name(self._watch)
            self._watch = None
        for registration in self._registrations:
            self.connection.unregister_object(registration)
        self._registrations.clear()

    def _register(self, *_args):
        self.connection.call(
            WATCHER, "/StatusNotifierWatcher", WATCHER, "RegisterStatusNotifierItem",
            GLib.Variant("(s)", (self.bus_name,)), None, Gio.DBusCallFlags.NONE, -1, None,
            self._registered)

    def _registered(self, connection, result):
        try:
            connection.call_finish(result)
        except GLib.Error as err:
            log.warning("Could not register top bar icon: %s", err.message)

    # -- StatusNotifierItem ---------------------------------------------------
    def _sni_property(self, _conn, _sender, _path, _iface, name):
        values = {
            "Category": GLib.Variant("s", "ApplicationStatus"),
            "Id": GLib.Variant("s", "maccy"),
            "Title": GLib.Variant("s", "Maccy"),
            "Status": GLib.Variant("s", "Active"),
            "WindowId": GLib.Variant("i", 0),
            "IconName": GLib.Variant("s", "" if self._pixmap else "edit-paste-symbolic"),
            "IconPixmap": GLib.Variant("a(iiay)", self._pixmap),
            "AttentionIconName": GLib.Variant("s", ""),
            "ToolTip": GLib.Variant("(sa(iiay)ss)", ("", [], "Maccy", "")),
            "ItemIsMenu": GLib.Variant("b", False),
            "Menu": GLib.Variant("o", MENU_PATH),
        }
        return values.get(name)

    def _sni_call(self, _conn, _sender, _path, _iface, method, _params, invocation):
        if method == "Activate":
            self.app.activate_action("toggle", None)
        elif method == "SecondaryActivate":
            self.app.activate_action("show", None)
        invocation.return_value(None)

    # -- DBusMenu ---------------------------------------------------------------
    def _on_changed(self):
        self._rebuild()
        self.revision += 1
        self.connection.emit_signal(None, MENU_PATH, "com.canonical.dbusmenu", "LayoutUpdated",
                                    GLib.Variant("(ui)", (self.revision, 0)))

    def _rebuild(self):
        entries = {}
        next_id = iter(range(1, 10_000))

        def add(label=None, callback=None, **extra):
            props = {}
            if label is None:
                props["type"] = GLib.Variant("s", "separator")
            else:
                props["label"] = GLib.Variant("s", label)
            for key, value in extra.items():
                props[key.replace("_", "-")] = value
            entries[next(next_id)] = (props, callback)

        add(_("Open Maccy"), lambda: self.app.activate_action("show", None))
        add()
        items = self.history.pinned + self.history.unpinned[:RECENT_ITEMS]
        for item in items:
            text = item.title or (_("Image") if item.image is not None else "")
            prefix = f"{item.pin.upper()}  " if item.pin else ""
            add(prefix + _label(text), lambda i=item: self.on_copy(i))
        if items:
            add()
        add(_("Pause capturing"), lambda: self.settings.__setitem__(
            "ignoreEvents", not self.settings["ignoreEvents"]),
            toggle_type=GLib.Variant("s", "checkmark"),
            toggle_state=GLib.Variant("i", int(self.settings["ignoreEvents"])))
        add(_("Clear"), lambda: self.app.activate_action("clear", None),
            enabled=GLib.Variant("b", bool(self.history.unpinned)))
        add(_("Preferences…"), lambda: self.app.activate_action("preferences", None))
        add()
        add(_("Quit"), lambda: self.app.activate_action("quit", None))
        self.entries = entries

    def _node(self, item_id, props):
        children = []
        if item_id == 0:
            children = [self._node(i, p) for i, (p, _cb) in self.entries.items()]
            props = {"children-display": GLib.Variant("s", "submenu")}
        return GLib.Variant("(ia{sv}av)", (item_id, props, children))

    def _menu_property(self, _conn, _sender, _path, _iface, name):
        return {
            "Version": GLib.Variant("u", 3),
            "TextDirection": GLib.Variant("s", "ltr"),
            "Status": GLib.Variant("s", "normal"),
            "IconThemePath": GLib.Variant("as", []),
        }.get(name)

    def _props(self, item_id):
        if item_id == 0:
            return {"children-display": GLib.Variant("s", "submenu")}
        entry = self.entries.get(item_id)
        return entry[0] if entry else {}

    def _menu_call(self, _conn, _sender, _path, _iface, method, params, invocation):
        if method == "GetLayout":
            parent = params.unpack()[0]
            if parent == 0:
                layout = self._node(0, {})
            else:
                layout = GLib.Variant("(ia{sv}av)", (parent, self._props(parent), []))
            invocation.return_value(GLib.Variant.new_tuple(GLib.Variant("u", self.revision), layout))
        elif method == "GetGroupProperties":
            ids = params.unpack()[0] or [0, *self.entries]
            result = [(i, self._props(i)) for i in ids if i == 0 or i in self.entries]
            invocation.return_value(GLib.Variant("(a(ia{sv}))", (result,)))
        elif method == "GetProperty":
            item_id, name = params.unpack()
            value = self._props(item_id).get(name)
            if value is None:
                invocation.return_dbus_error("com.canonical.dbusmenu.Error", "No such property")
            else:
                invocation.return_value(GLib.Variant("(v)", (value,)))
        elif method == "Event":
            item_id, event, _data, _timestamp = params.unpack()
            self._event(item_id, event)
            invocation.return_value(None)
        elif method == "EventGroup":
            errors = []
            for item_id, event, _data, _timestamp in params.unpack()[0]:
                if item_id not in self.entries:
                    errors.append(item_id)
                self._event(item_id, event)
            invocation.return_value(GLib.Variant("(ai)", (errors,)))
        elif method == "AboutToShow":
            invocation.return_value(GLib.Variant("(b)", (False,)))
        elif method == "AboutToShowGroup":
            invocation.return_value(GLib.Variant("(aiai)", ([], [])))
        else:
            invocation.return_dbus_error("org.freedesktop.DBus.Error.UnknownMethod", method)

    def _event(self, item_id, event):
        entry = self.entries.get(item_id)
        if event == "clicked" and entry and entry[1]:
            # Defer: the menu closes first, and callbacks may rebuild the layout.
            callback = entry[1]
            GLib.idle_add(lambda: (callback(), GLib.SOURCE_REMOVE)[1])
