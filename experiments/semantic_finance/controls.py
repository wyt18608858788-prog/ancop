"""Trusted controls for the synthetic monthly-surplus comparison."""

from ancl.core import PlanningError
from ancl.demo import subtract
from ancl.evidence import Lineage, assess_independence, scalar_representation_equal, scalar_value_equal
from ancl.reference import checked_amount

from .data import DEFAULT, DIMENSIONS, fixture, scope_key
from .host import finance_resolver


def resolve_monthly(scope, feeds):
    key = scope_key(scope)
    target = "CheckedSurplus" if feeds.has_reference(key) else "Surplus"
    return finance_resolver(feeds).resolve(target, scope=scope)


def monthly_ancop(scope, feeds):
    resolved = resolve_monthly(scope, feeds)
    if resolved.execution is None:
        raise PlanningError(resolved.planning)
    return resolved.execution.result.payload, resolved.execution.whole_verification


def monthly_python(scope, feeds):
    key = scope_key(scope)
    revenue, expense = feeds.read("Revenue", key), feeds.read("Expense", key)
    if min(checked_amount(revenue, "Revenue", key), checked_amount(expense, "Expense", key)) < 0:
        raise ValueError("revenue and expense must be nonnegative")
    amount = subtract(revenue, expense, "Surplus").payload
    if not feeds.has_reference(key):
        return amount, "UNVERIFIED"
    reference = checked_amount(feeds.read("Reference", key), "Reference", key)
    if not scalar_value_equal(amount, reference):
        raise ValueError("independent verification failed")
    primary = Lineage.observation("alpha-ledger", feeds.origins)
    archive = Lineage.observation("closed-period-book", feeds.origins)
    verified = (assess_independence(primary, archive, direct=True) is None
                and scalar_representation_equal(amount, reference))
    return amount, "VERIFIED" if verified else "UNVERIFIED"


def main():
    scope = dict(zip(DIMENSIONS, DEFAULT))
    feeds = fixture()
    resolved = resolve_monthly(scope, feeds)
    print(f"{resolved.status}: {resolved.execution.result.payload} {resolved.execution.whole_verification}")
    print(" -> ".join(step["contract"] for step in resolved.execution.trace))
    print("Python control:", *monthly_python(scope, feeds))


if __name__ == "__main__":
    main()
