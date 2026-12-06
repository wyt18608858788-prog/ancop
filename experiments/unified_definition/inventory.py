"""Compose a Python-defined view over the existing inventory capability."""

from __future__ import annotations

from ancl.capability_definition import build_catalog, capability
from ancl.demo import catalog, demo
from ancl.semantic import Resolver
from ancl.syntax import TypeDecl


@capability("DescribeStock", version=1, effect="pure")
def describe_stock(available: "Available<$D,$I>") -> "StockSummary<$D,$I>":
    depot, item = available.attrs
    return f"{depot}/{item}: {available.payload:f} available"


STOCK = build_catalog("stock_summary", describe_stock, types=(TypeDecl("StockSummary", ("Depot", "Item"), "text"),))


def inventory_summary(grants):
    host = demo(catalogs={"assets": catalog("assets")})
    resolver = Resolver(host, ("assets",), frozenset(grants), frozenset({"pure", "read"}))
    return STOCK.register(resolver).resolve("StockSummary", scope={"Depot": "Depot1", "Item": "Gloves"})


if __name__ == "__main__":
    print(inventory_summary({"assets.read"}).execution.result.payload)
