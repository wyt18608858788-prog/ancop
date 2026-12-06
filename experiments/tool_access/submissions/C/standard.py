from __future__ import annotations

from decimal import Decimal
from ancl import TypeDecl, build_catalog, capability
from experiments.tool_access.access import connect
from experiments.tool_access.stock import DIMENSIONS, stock_scope

@capability("CalculateReplenishment", version=1, effect="pure")
def _calculate(available: "AvailableStock<$D,$I,$U>", target: "TargetStock<$D,$I,$U>") -> "Replenishment<$D,$I,$U>":
    return max(Decimal(0), target.payload - available.payload)

_catalog = build_catalog("replenishment", _calculate, types=(TypeDecl("Replenishment", DIMENSIONS, "decimal"),))

def replenishment(scope, stock, grants) -> Decimal:
    stock_scope(scope)
    result = _catalog.register(connect(stock, grants)).resolve("Replenishment", scope=scope)
    if result.status != "SAT" or result.result is None:
        raise ValueError(f"Replenishment planning failed: {result.status}: {result.diagnostics}")
    return result.result.payload
