"""015 finance tasks expressed as unified capability definitions."""

from __future__ import annotations

from ancl.capability_definition import build_catalog, capability
from ancl.core import PlanningError
from ancl.syntax import TypeDecl
from experiments.semantic_finance.host import finance_resolver
from experiments.standard_tools.data import DEFAULT, DIMENSIONS, change_amount, direction, fixture, period_scopes


@capability("CompareSurplus", version=1, effect="pure")
def compare_surplus(
    current: "Surplus<$O,$Now,Accrual,$C>",
    comparison: "Surplus<$O,$Prior,Accrual,$C>",
) -> "SurplusChange<$O,$Now,$Prior,Accrual,$C>":
    org, now, basis, currency = current.attrs
    period_scopes(dict(zip(DIMENSIONS, (org, now, comparison.attrs[1], basis, currency))))
    return change_amount(current.payload, comparison.payload)


@capability("FormatOperationsReport", version=1, effect="pure")
def format_report(
    surplus: "SurplusChange<$O,$Now,$Prior,Accrual,$C>",
    current_revenue: "Revenue<$O,$Now,Accrual,$C>",
    comparison_revenue: "Revenue<$O,$Prior,Accrual,$C>",
    current_expense: "Expense<$O,$Now,Accrual,$C>",
    comparison_expense: "Expense<$O,$Prior,Accrual,$C>",
) -> "OperationsReport<$O,$Now,$Prior,Accrual,$C>":
    org, now, prior, basis, currency = surplus.attrs
    amount = surplus.payload
    revenue = change_amount(current_revenue.payload, comparison_revenue.payload)
    expense = change_amount(current_expense.payload, comparison_expense.payload)
    return "\n".join((
        f"科室: {org}", f"当期: {now}", f"对比期: {prior}",
        f"口径: {basis}", f"货币: {currency}",
        f"结余变化: {amount:f}", f"收入变化: {revenue:f}",
        f"费用变化: {expense:f}", f"结余方向: {direction(amount)}",
    ))


SURPLUS_TYPE = TypeDecl("SurplusChange", DIMENSIONS, "decimal")
REPORT_TYPE = TypeDecl("OperationsReport", DIMENSIONS, "text")
STANDARD = build_catalog("standard", compare_surplus, types=(SURPLUS_TYPE,))
REPORT = build_catalog("operations_report", format_report, types=(REPORT_TYPE,))


def standard_resolver(feeds):
    return STANDARD.register(finance_resolver(feeds))


def report_resolver(feeds):
    return REPORT.register(standard_resolver(feeds))


def _run(resolver, target, scope):
    outcome = resolver.resolve(target, scope=scope)
    if outcome.execution is None:
        raise PlanningError(outcome.planning)
    return outcome.execution.result.payload


def surplus_change(scope, feeds):
    period_scopes(scope)
    amount = _run(standard_resolver(feeds), "SurplusChange", scope)
    return amount, direction(amount)


def operations_report(scope, feeds):
    period_scopes(scope)
    return _run(report_resolver(feeds), "OperationsReport", scope)


if __name__ == "__main__":
    scope = dict(zip(DIMENSIONS, DEFAULT))
    feeds = fixture()
    print(surplus_change(scope, feeds))
    print(operations_report(scope, feeds))
