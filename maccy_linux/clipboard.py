"""Clipboard watcher and writer.

The app runs on the X11 GDK backend (XWayland): GNOME's compositor mirrors
the Wayland clipboard to X11, where GTK receives change notifications even
when the window is hidden. Native Wayland clients cannot do this on GNOME.
"""
import logging
import re

import gi

gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, GObject  # noqa: E402

from .storage import (  # noqa: E402
    HTML_TYPE, PNG_TYPE, RTF_TYPE, TEXT_TYPE, URI_LIST_TYPE, HistoryItem,
)

log = logging.getLogger(__name__)

GNOME_FILES_TYPE = "x-special/gnome-copied-files"
MAX_CONTENT_BYTES = 32 * 1024 * 1024
IMAGE_MIME_PREFIX = "image/"
RTF_MIMES = ("text/rtf", "application/rtf")


class ClipboardWatcher:
    def __init__(self, history, settings):
        self.history = history
        self.settings = settings
        self.clipboard = Gdk.Display.get_default().get_clipboard()
        self._generation = 0
        self.clipboard.connect("changed", self._on_changed)

    # -- reading ------------------------------------------------------------
    def _on_changed(self, clipboard):
        self._generation += 1
        if clipboard.is_local():
            return
        if self.settings["ignoreEvents"]:
            if self.settings["ignoreOnlyNextEvent"]:
                self.settings["ignoreEvents"] = False
                self.settings["ignoreOnlyNextEvent"] = False
            return

        mimes = set(clipboard.get_formats().get_mime_types() or [])
        ignored = set(self.settings["ignoredMimeTypes"])
        if mimes & ignored:
            log.info("Ignoring clipboard change with ignored type: %s", mimes & ignored)
            return

        generation = self._generation
        item = HistoryItem()
        pending = []

        def done(name):
            pending.remove(name)
            if not pending and generation == self._generation:
                self._finish(item)

        def read_bytes(mime, store_as=None):
            pending.append(mime)

            def on_stream(cb, result):
                try:
                    stream, _ = cb.read_finish(result)
                except GLib.Error as err:
                    log.debug("read %s failed: %s", mime, err.message)
                    done(mime)
                    return
                _read_all(stream, lambda data: (_store(store_as or mime, data), done(mime)))

            self.clipboard.read_async([mime], GLib.PRIORITY_DEFAULT, None, on_stream)

        def _store(kind, data):
            if data and len(data) <= MAX_CONTENT_BYTES:
                item.contents[kind] = data

        has_text = clipboard.get_formats().contain_gtype(GObject.TYPE_STRING) or any(
            m.startswith("text/plain") for m in mimes
        )
        if self.settings["storeText"] and has_text:
            pending.append("text")

            def on_text(cb, result):
                try:
                    text = cb.read_text_finish(result)
                except GLib.Error:
                    text = None
                if text:
                    _store(TEXT_TYPE, text.encode("utf-8"))
                done("text")

            self.clipboard.read_text_async(None, on_text)
            if HTML_TYPE in mimes:
                read_bytes(HTML_TYPE)
            rtf = next((m for m in RTF_MIMES if m in mimes), None)
            if rtf:
                read_bytes(rtf, RTF_TYPE)

        if self.settings["storeFiles"]:
            if URI_LIST_TYPE in mimes:
                read_bytes(URI_LIST_TYPE)
            if GNOME_FILES_TYPE in mimes:
                read_bytes(GNOME_FILES_TYPE)

        if self.settings["storeImages"] and any(m.startswith(IMAGE_MIME_PREFIX) for m in mimes):
            pending.append("image")

            def on_texture(cb, result):
                try:
                    texture = cb.read_texture_finish(result)
                except GLib.Error:
                    texture = None
                if texture is not None:
                    _store(PNG_TYPE, texture.save_to_png_bytes().get_data())
                done("image")

            self.clipboard.read_texture_async(None, on_texture)

        if not pending:
            log.debug("Nothing to store for types %s", mimes)

    def _finish(self, item):
        if not item.contents:
            return
        text = item.text
        if text is not None:
            for pattern in self.settings["ignoreRegexp"]:
                try:
                    if re.search(pattern, text):
                        log.info("Ignoring clipboard text matching %r", pattern)
                        return
                except re.error:
                    continue
        self.history.add(item)

    # -- writing ------------------------------------------------------------
    def copy(self, item, plain=False):
        providers = []
        text = item.text
        if text is not None:
            providers.append(Gdk.ContentProvider.new_for_value(text))
        if not plain or text is None:
            for kind, value in item.contents.items():
                if kind == TEXT_TYPE:
                    continue
                if kind == PNG_TYPE:
                    try:
                        texture = Gdk.Texture.new_from_bytes(GLib.Bytes.new(value))
                        providers.append(Gdk.ContentProvider.new_for_value(texture))
                    except GLib.Error:
                        pass
                providers.append(Gdk.ContentProvider.new_for_bytes(kind, GLib.Bytes.new(value)))
        if providers:
            self.clipboard.set_content(Gdk.ContentProvider.new_union(providers))

    def clear(self):
        self.clipboard.set_content(None)


def _read_all(stream, callback, chunks=None):
    chunks = [] if chunks is None else chunks

    def on_bytes(source, result):
        try:
            data = source.read_bytes_finish(result).get_data()
        except GLib.Error:
            data = b""
        if data and sum(map(len, chunks)) <= MAX_CONTENT_BYTES:
            chunks.append(data)
            source.read_bytes_async(65536, GLib.PRIORITY_DEFAULT, None, on_bytes)
        else:
            source.close_async(GLib.PRIORITY_DEFAULT, None, None)
            callback(b"".join(chunks))

    stream.read_bytes_async(65536, GLib.PRIORITY_DEFAULT, None, on_bytes)

