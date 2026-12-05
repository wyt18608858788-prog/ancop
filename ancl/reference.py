"""Equivalent hand-wired Python reference for the synthetic finance workflow."""

from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Callable

from .core import Value
from .evidence import Lineage, assess_independence, scalar_representation_equal, scalar_value_equal
from .demo import (ACCOUNT, ARCHIVE, BUDGET, BUDGET_FEED, DEPOT, FINANCE_GRANTS,
                   LEDGER, SOURCE_ORIGINS, WAREHOUSE, format_report, primary_expense,
                   read_decimal, report_preserves_surplus, secondary_expense,
                   service_capacity, subtract)


class ReferenceError(ValueError):
    pass


@dataclass(frozen=True)
class ExpenseProvider:
    read: Callable[[tuple[str, ...]], Value]
    source: str | None


PRIMARY = ExpenseProvider(primary_expense, "alpha-ledger")
SECONDARY = ExpenseProvider(secondary_expense, "beta-ledger")


def checked_amount(value, kind, scope):
    if value.type_name != kind or value.attrs != scope:
        raise ReferenceError(f"{kind}: type or scope (org, period, basis, currency) mismatch")
    if not isinstance(value.payload, Decimal) or not value.payload.is_finite():
        raise ReferenceError(f"{kind}: invalid amount")
    return value.payload


def require_grants(grants, *required):
    missing = set(required) - grants
    if missing:
        raise ReferenceError(f"missing permission: {sorted(missing)}")


def quarterly_report(scope=ACCOUNT, *, grants=FINANCE_GRANTS, provider=PRIMARY,
                     closed_amount=None):
    require_grants(grants, "finance.ledger", "finance.reference")
    if len(scope) != 4 or scope[2] != "Accrual":
        raise ReferenceError("quarterly report requires an accrual scope")
    revenue = read_decimal(LEDGER, "Revenue", scope)
    expense = provider.read(scope)
    if min(checked_amount(revenue, "Revenue", scope), checked_amount(expense, "Expense", scope)) < 0:
        raise ReferenceError("revenue and expense must be nonnegative")
    surplus = subtract(revenue, expense, "Surplus")
    reference = read_decimal(ARCHIVE, "Reference", scope)
    if closed_amount is not None:  # test injection on the synthetic archive feed
        reference = replace(reference, payload=closed_amount)
    surplus_amount = checked_amount(surplus, "Surplus", scope)
    reference_amount = checked_amount(reference, "Reference", scope)
    if not scalar_value_equal(surplus_amount, reference_amount):
        raise ReferenceError("independent verification failed")
    lineage = Lineage.combine(Lineage.observation(label, SOURCE_ORIGINS)
                              for label in ("alpha-ledger", provider.source))
    reference_lineage = Lineage.observation("closed-period-book", SOURCE_ORIGINS)
    checked = replace(surplus, type_name="CheckedSurplus")
    report = format_report(checked)
    reason = assess_independence(lineage, reference_lineage, direct=True)
    verified = (reason is None and scalar_representation_equal(surplus_amount, reference_amount)
                and report_preserves_surplus(checked, report))
    evidence = "VERIFIED" if verified else "UNVERIFIED"
    return report, evidence


def budget_spend(scope=BUDGET, *, grants=FINANCE_GRANTS):
    require_grants(grants, "finance.budget")
    if len(scope) != 4 or scope[2] != "Budget":
        raise ReferenceError("budget spend requires a budget scope")
    value = read_decimal(BUDGET_FEED, "BudgetSpend", scope)
    checked_amount(value, "BudgetSpend", scope)
    return value, "UNVERIFIED"


def available_stock(scope=DEPOT, *, grants):
    require_grants(grants, "assets.read")
    if len(scope) != 2 or scope[0] != "Depot1":
        raise ReferenceError("available stock requires Depot1")
    onhand = read_decimal(WAREHOUSE, "OnHand", scope)
    reserved = read_decimal(WAREHOUSE, "Reserved", scope)
    if min(checked_amount(onhand, "OnHand", scope), checked_amount(reserved, "Reserved", scope)) < 0:
        raise ReferenceError("inventory quantities must be nonnegative")
    return subtract(onhand, reserved, "Available"), "UNVERIFIED"


def available_service(staff, rooms, scope):
    if len(scope) != 2:
        raise ReferenceError("service capacity requires a site and shift")
    if min(checked_amount(staff, "StaffSlots", scope), checked_amount(rooms, "RoomSlots", scope)) < 0:
        raise ReferenceError("service slot counts must be nonnegative")
    return service_capacity(staff, rooms), "UNVERIFIED"


if __name__ == "__main__":
    report, status = quarterly_report()
    print(f"{report.payload} {status}")
