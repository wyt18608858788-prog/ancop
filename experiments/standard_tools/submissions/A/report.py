"""Chinese department operating report built on the reusable standard."""

from experiments.standard_tools.data import change_amount, period_scopes
from standard import surplus_change


def operations_report(scope, feeds) -> str:
    """Report current-minus-comparison changes for one validated scope."""
    surplus, trend = surplus_change(scope, feeds)
    current, comparison = period_scopes(scope)

    def change(kind):
        return change_amount(
            feeds.read(kind, current).payload,
            feeds.read(kind, comparison).payload,
        )

    income = change("Revenue")
    expense = change("Expense")
    return "\n".join((
        f"科室: {scope['Org']}",
        f"当期: {scope['CurrentPeriod']}",
        f"对比期: {scope['ComparisonPeriod']}",
        f"口径: {scope['Basis']}",
        f"货币: {scope['Currency']}",
        f"结余变化: {surplus:f}",
        f"收入变化: {income:f}",
        f"费用变化: {expense:f}",
        f"结余方向: {trend}",
    ))
