"""Shared synthetic inputs and business rules for the two-round tool study."""

import re
from collections.abc import Mapping
from dataclasses import replace
from decimal import Context, Decimal, Inexact, localcontext

from ancl.semantics import Value
from experiments.semantic_finance.data import Scope, finance_amount, fixture as monthly_fixture

DIMENSIONS = ("Org", "CurrentPeriod", "ComparisonPeriod", "Basis", "Currency")
DEFAULT = ("Cardiology", "M2026_01", "M2025_01", "Accrual", "CNY")
MONTH = re.compile(r"M([0-9]{4})_(0[1-9]|1[0-2])")
ATOM = re.compile(r"[A-Za-z_][A-Za-z_0-9]*")


def period_scopes(scope: Mapping[str, str]) -> tuple[Scope, Scope]:
    """Bind two accrual scopes for the same department, currency and calendar month."""
    if not isinstance(scope, Mapping) or set(scope) != set(DIMENSIONS):
        raise ValueError("expected exactly Org, CurrentPeriod, ComparisonPeriod, Basis and Currency")
    org, current, comparison, basis, currency = (scope[role] for role in DIMENSIONS)
    if not all(isinstance(value, str) and ATOM.fullmatch(value) for value in scope.values()):
        raise ValueError("expected concrete finance scope identifiers")
    now, prior = MONTH.fullmatch(current), MONTH.fullmatch(comparison)
    if (not now or not prior or int(prior[1]) < 1 or int(now[1]) != int(prior[1]) + 1
            or now[2] != prior[2]):
        raise ValueError("comparison must be the same calendar month of the previous year")
    if basis != "Accrual":
        raise ValueError("operating changes require an accrual scope")
    return (org, current, basis, currency), (org, comparison, basis, currency)


def change_amount(current: Decimal, comparison: Decimal) -> Decimal:
    """Subtract two signed finance amounts exactly within the change domain."""
    for amount in (current, comparison):
        finance_amount(Value("Surplus", (), amount))
    # The largest magnitude is twice the baseline limit, with 37 integer
    # positions and at most two fractional places. No rounding is needed.
    with localcontext(Context(prec=39)) as ctx:
        ctx.traps[Inexact] = True
        return current - comparison


def direction(change: Decimal) -> str:
    return "增加" if change > 0 else "减少" if change < 0 else "持平"


def fixture():
    feeds = monthly_fixture()
    ledger = dict(feeds.ledger)
    for org, currency, revenue, expense in (
        ("Cardiology", "CNY", "1200.00", "1000.00"),
        ("Neurology", "CNY", "675.00", "525.00"),
        ("Cardiology", "USD", "100.00", "85.00"),
    ):
        scope = (org, "M2025_01", "Accrual", currency)
        ledger["Revenue", scope] = revenue
        ledger["Expense", scope] = expense
    return replace(feeds, ledger=ledger)
