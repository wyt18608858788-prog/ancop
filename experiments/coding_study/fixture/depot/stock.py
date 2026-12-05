"""Depot inventory and stock policies."""


def on_hand(catalog, depot, part):
    return catalog[depot, part].on_hand


def reserved(catalog, depot, part):
    return catalog[depot, part].reserved


def available(onhand, reserved):
    return max(0, onhand - reserved)


def fill(available, requested):
    return min(available, requested)


def require_count(count):
    if type(count) is not int or count < 0:
        raise ValueError("quantity must be a nonnegative integer")
