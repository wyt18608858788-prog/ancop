"""Ordinary Python view of the shared stock operations."""

from .stock import PERMISSIONS, net_stock, read_quantity, stock_scope


class Inventory:
    def __init__(self, stock, grants):
        self._stock = stock
        self._grants = frozenset(grants)

    def _read(self, kind, attrs):
        permission = PERMISSIONS[kind]
        if permission not in self._grants:
            raise ValueError(f"missing permission {permission}")
        return read_quantity(self._stock, kind, attrs)

    def available(self, scope):
        """Count physically stocked units minus reserved units. Backorders can give a negative count."""
        attrs = stock_scope(scope)
        return net_stock(self._read("OnHandStock", attrs), self._read("ReservedStock", attrs)).payload

    def target(self, scope):
        """Read the configured target in the requested depot, item and unit."""
        return self._read("TargetStock", stock_scope(scope)).payload
