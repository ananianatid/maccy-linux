"""Pin keys and pin ordering (port of PinManager/PinOrder)."""
import random

# Ctrl+<key> selects a pin in the popup. Keys reserved by text editing or
# the app itself are excluded: a (select all), c (copy), v (paste),
# x (cut), z (undo), q (quit), w (close), "," (preferences), p (pin action
# uses Alt+P but keep it free to avoid confusion).
SUPPORTED_PINS = frozenset([
    "b", "d", "e", "f", "g", "h", "i", "j", "k", "l", "m", "n", "o",
    "r", "s", "t", "u", "y",
    "[", "]", ";", "'", ".", "/", "-", "=", "\\",
])


def sorted_pins(pins):
    """Letters first, then symbols."""
    return sorted(pins, key=lambda p: (not p[:1].isalpha(), p))


def _unique(pins):
    result = []
    for pin in pins:
        if pin and pin not in result:
            result.append(pin)
    return result


def reconcile_order(order, assigned):
    """Keep known order for assigned pins, append newly assigned ones."""
    assigned = _unique(assigned)
    assigned_set = set(assigned)
    order = [p for p in _unique(order) if p in assigned_set]
    order += [p for p in assigned if p not in order]
    return order


def available_pins(assigned):
    return sorted_pins(SUPPORTED_PINS - set(p for p in assigned if p))


def random_available_pin(assigned, rng=random):
    pins = available_pins(assigned)
    return rng.choice(pins) if pins else None
