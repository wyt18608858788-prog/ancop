"""Read-only replenishment recommendation composed from inventory capabilities."""
from __future__ import annotations

from decimal import Decimal

from ancl.capability_definition import build_catalog, capability
from ancl.semantic import Resolver
from ancl.syntax import TypeDecl
from experiments.tool_access.host import inventory_host
from experiments.tool_access.stock import DIMENSIONS, stock_scope


@capability("CalculateReplenishment", version=1, effect="pure")
def calculate_replenishment(
    available: "AvailableStock<$D,$I,$U>",
    target: "TargetStock<$D,$I,$U>",
) -> "Replenishment<$D,$I,$U>":
    return max(Decimal(0), target.payload - available.payload)


_CATALOG = build_catalog(
    "replenishment", calculate_replenishment,
    types=(TypeDecl("Replenishment", DIMENSIONS, "decimal"),),
)


def replenishment(scope, stock, grants) -> Decimal:
    """Recommend a quantity for one exact depot, item and unit."""
    attrs = stock_scope(scope)
    try:
        resolver = Resolver(inventory_host(stock), ("stock",), grants, frozenset({"pure", "read"}))
    except TypeError as error:
        raise ValueError("invalid grants") from error
    result = _CATALOG.register(resolver).resolve("Replenishment", scope=dict(zip(DIMENSIONS, attrs)))
    if result.execution is None:
        raise ValueError(f"replenishment plan unavailable: {result.planning.diagnostics}")
    return result.execution.result.payload
