"""Reusable year-over-year operating surplus comparison."""

from experiments.semantic_finance.data import calculate_surplus
from experiments.standard_tools.data import change_amount, direction, period_scopes


def surplus_change(scope, feeds):
    """Return the current-minus-prior surplus and its Chinese direction label."""
    current_scope, comparison_scope = period_scopes(scope)

    def surplus(key):
        return calculate_surplus(
            feeds.read("Revenue", key), feeds.read("Expense", key)
        ).payload

    amount = change_amount(surplus(current_scope), surplus(comparison_scope))
    return amount, direction(amount)
