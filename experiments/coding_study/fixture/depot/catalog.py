"""Read a scoped snapshot of synthetic inventory and prices."""

import csv
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path


@dataclass(frozen=True)
class Row:
    on_hand: int
    reserved: int
    unit_price: Decimal


def load_catalog(path):
    """Load a CSV snapshot keyed by (depot, part)."""
    rows = {}
    with Path(path).open(encoding="utf-8", newline="") as source:
        for entry in csv.DictReader(source):
            key = (entry["depot"], entry["part"])
            row = Row(int(entry["on_hand"]), int(entry["reserved"]),
                      Decimal(entry["unit_price"]))
            if (not all(key) or key in rows or min(row.on_hand, row.reserved) < 0
                    or not row.unit_price.is_finite() or row.unit_price < 0):
                raise ValueError("invalid or duplicate catalog row")
            rows[key] = row
    return rows
