"""A small public example of calling and extending a registered tool."""

from __future__ import annotations

from decimal import Decimal

from ancl import TypeDecl, build_catalog, capability
from experiments.semantic_authoring.stock import DIMENSIONS, GRANTS, connect, fixture


@capability("LabelAvailable", version=1, effect="pure")
def label_available(stock: "AvailableStock<$D,$I,$U>") -> "AvailabilityLabel<$D,$I,$U>":
    return f"available={stock.payload:f}"


def main():
    resolver = connect(fixture(), GRANTS)
    scope = {"Depot": "WardA", "Item": "Gloves", "Unit": "Each"}
    print(resolver.describe("AvailableStock"))
    assert resolver.resolve("AvailableStock", scope=scope).result.payload == Decimal(70)
    label = TypeDecl("AvailabilityLabel", DIMENSIONS, "text")
    extended = build_catalog("labels", label_available, types=(label,)).register(resolver)
    assert extended.resolve("AvailabilityLabel", scope=scope).result.payload == "available=70"
    print("EXAMPLE_OK")


if __name__ == "__main__":
    main()
