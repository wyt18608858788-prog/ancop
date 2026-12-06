"""Synthetic, exact stock readings shared by all three arms."""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from types import MappingProxyType

from ancl.demo import subtract
from ancl.semantics import Value
from ancl.syntax import atom

DIMENSIONS = ("Depot", "Item", "Unit")
DEFAULT = ("WardA", "Gloves", "Each")
PERMISSIONS = MappingProxyType({
    "OnHandStock": "stock.read", "ReservedStock": "stock.read",
    "TargetStock": "stock.target", "InTransitStock": "stock.read",
})
GRANTS = frozenset(PERMISSIONS.values())


@dataclass(frozen=True)
class Stock:
    rows: Mapping[tuple[str, tuple[str, str, str]], int]

    def __post_init__(self):
        object.__setattr__(self, "rows", MappingProxyType(dict(self.rows)))


def stock_scope(scope):
    if not isinstance(scope, Mapping) or set(scope) != set(DIMENSIONS):
        raise ValueError("scope requires exactly Depot, Item and Unit")
    attrs = tuple(scope[name] for name in DIMENSIONS)
    if not all(map(atom, attrs)) or attrs[2] not in ("Each", "Box"):
        raise ValueError("scope requires concrete identifiers and a Unit of Each or Box")
    return attrs


def read_quantity(stock, kind, attrs):
    try:
        count = stock.rows[kind, attrs]
    except KeyError:
        raise ValueError(f"missing {kind} for {attrs}") from None
    if type(count) is not int or not 0 <= count <= 10**12:
        raise ValueError(f"{kind} for {attrs}: expected a whole quantity from 0 to 10^12")
    return Value(kind, attrs, Decimal(count))


def net_stock(on_hand, reserved):
    return subtract(on_hand, reserved, "AvailableStock")


def fixture():
    rows = {}
    for attrs, quantities in (
        (DEFAULT, (100, 30, 90, 200)),
        (("WardA", "Mask", "Each"), (90, 20, 60, 0)),
        (("WardB", "Gloves", "Each"), (5, 9, 10, 50)),
        (("WardA", "Gloves", "Box"), (12, 2, 13, 40)),
        (("WardB", "Mask", "Each"), (7, 0, None, 500)),
        (("WardB", "Mask", "Box"), (None, None, 9, None)),
    ):
        for kind, quantity in zip(PERMISSIONS, quantities):
            if quantity is not None:
                rows[kind, attrs] = quantity
    return Stock(rows)
