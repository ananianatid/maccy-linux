"""In-memory history backed by Storage (port of History.swift + PinManager)."""
import time

# GNOME re-announces the same selection when the source app exits or the
# clipboard is mirrored between Wayland and X11; don't count those as copies.
REANNOUNCE_WINDOW = 2.0

from . import pins as pinlib
from .sorter import sort_items
from .storage import HistoryItem


class History:
    def __init__(self, storage, settings, now=time.time):
        self.storage = storage
        self.settings = settings
        self.now = now
        self.items: list[HistoryItem] = storage.load()
        self._listeners = []
        self._reconcile_pin_order()
        self.limit_size(settings["historySize"])

    # -- observation --------------------------------------------------------
    def connect(self, listener):
        self._listeners.append(listener)

    def _changed(self):
        for listener in list(self._listeners):
            listener()

    # -- queries ------------------------------------------------------------
    def sorted(self):
        return sort_items(
            self.items,
            by=self.settings["sortBy"],
            pin_to=self.settings["pinTo"],
            pin_order=self.settings["pinOrder"],
        )

    @property
    def pinned(self):
        return [i for i in self.sorted() if i.pin is not None]

    @property
    def unpinned(self):
        return [i for i in self.sorted() if i.pin is None]

    def by_pin(self, pin):
        return next((i for i in self.items if i.pin == pin), None)

    # -- mutations ----------------------------------------------------------
    def add(self, item: HistoryItem) -> HistoryItem:
        if not item.contents:
            return item
        if not item.title:
            item.title = item.generate_title()
        existing = next((i for i in self.items if i is not item and i.supersedes(item)), None)
        if existing is not None:
            now = self.now()
            newest = max(self.items, key=lambda i: i.last_copied_at)
            if existing is newest and now - existing.last_copied_at < REANNOUNCE_WINDOW:
                return existing
            existing.last_copied_at = now
            existing.number_of_copies += 1
            self.storage.update(existing)
            self._changed()
            return existing

        item.first_copied_at = item.last_copied_at = self.now()
        self.storage.insert(item)
        self.items.append(item)
        self.limit_size(self.settings["historySize"])
        self._changed()
        return item

    def bump(self, item: HistoryItem):
        """Record that an item was selected from the popup."""
        item.last_copied_at = self.now()
        item.number_of_copies += 1
        self.storage.update(item)
        self._changed()

    def limit_size(self, max_size):
        unpinned = self.unpinned
        if len(unpinned) > max_size:
            self._delete(unpinned[max(max_size, 0):])

    def delete(self, item: HistoryItem):
        self._delete([item])
        self._changed()

    def _delete(self, items):
        doomed = set(map(id, items))
        self.items = [i for i in self.items if id(i) not in doomed]
        self.storage.delete(items)
        if any(i.pin for i in items):
            self._reconcile_pin_order()

    def clear(self):
        """Remove all unpinned items."""
        self._delete([i for i in self.items if i.pin is None])
        self._changed()

    def clear_all(self):
        self._delete(list(self.items))
        self.settings["pinOrder"] = []
        self._changed()

    def toggle_pin(self, item: HistoryItem):
        if item.pin is None:
            pin = pinlib.random_available_pin([i.pin for i in self.items])
            if pin is None:
                return
            item.pin = pin
            self.settings["pinOrder"] = self.settings["pinOrder"] + [pin]
        else:
            pin, item.pin = item.pin, None
            self.settings["pinOrder"] = [p for p in self.settings["pinOrder"] if p != pin]
        self.storage.update(item)
        self.limit_size(self.settings["historySize"])
        self._changed()

    def set_pin(self, item: HistoryItem, pin: str) -> bool:
        if pin not in pinlib.SUPPORTED_PINS or item.pin == pin:
            return False
        if any(i is not item and i.pin == pin for i in self.items):
            return False
        old = item.pin
        item.pin = pin
        order = [p for p in self.settings["pinOrder"] if p != pin]
        if old in order:
            order[order.index(old)] = pin
        else:
            order.append(pin)
        self.settings["pinOrder"] = order
        self.storage.update(item)
        self._changed()
        return True

    def move_pin(self, item: HistoryItem, offset: int):
        order = [i.pin for i in self.pinned]
        if item.pin not in order:
            return
        idx = order.index(item.pin)
        new = max(0, min(len(order) - 1, idx + offset))
        order.insert(new, order.pop(idx))
        self.settings["pinOrder"] = order
        self._changed()

    def rename(self, item: HistoryItem, title: str):
        item.title = title
        self.storage.update(item)
        self._changed()

    def _reconcile_pin_order(self):
        order = pinlib.reconcile_order(self.settings["pinOrder"], [i.pin for i in self.items if i.pin])
        if order != self.settings["pinOrder"]:
            self.settings["pinOrder"] = order
