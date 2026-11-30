"""Ordering of history items (port of Sorter.swift)."""


def sort_items(items, by="lastCopiedAt", pin_to="top", pin_order=()):
    key = {
        "firstCopiedAt": lambda i: i.first_copied_at,
        "numberOfCopies": lambda i: i.number_of_copies,
    }.get(by, lambda i: i.last_copied_at)

    unpinned = sorted((i for i in items if i.pin is None), key=key, reverse=True)
    pinned = [i for i in items if i.pin is not None]
    by_pin = {i.pin: i for i in pinned}
    ordered = [by_pin[p] for p in pin_order if p in by_pin]
    order_set = set(pin_order)
    ordered += [i for i in pinned if i.pin not in order_set]

    return unpinned + ordered if pin_to == "bottom" else ordered + unpinned
