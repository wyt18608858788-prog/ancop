from decimal import Decimal

from experiments.tool_access.python_tools import Inventory


def replenishment(scope, stock, grants) -> Decimal:
    """Return the target shortfall for one depot, item, and unit."""
    try:
        inventory = Inventory(stock, grants)
        available = inventory.available(scope)
        target = inventory.target(scope)
        return max(Decimal(0), target - available)
    except (TypeError, AttributeError, KeyError) as exc:
        raise ValueError("invalid inventory data or permissions") from exc
