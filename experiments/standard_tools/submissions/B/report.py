"""Chinese operations report built from the reusable finance capabilities."""

from pathlib import Path

from ancl.semantics import Value
from ancl.syntax import parse
from experiments.standard_tools.data import change_amount, direction, period_scopes
from experiments.standard_tools.registration import extend
from standard import standard_resolver


def _format_report(inputs, parameters):
    surplus = inputs["surplus"].payload
    revenue = change_amount(inputs["current_revenue"].payload,
                            inputs["comparison_revenue"].payload)
    expense = change_amount(inputs["current_expense"].payload,
                            inputs["comparison_expense"].payload)
    org, now, prior, currency = (parameters[k] for k in ("O", "Now", "Prior", "C"))
    text = "\n".join((
        f"科室: {org}", f"当期: {now}", f"对比期: {prior}",
        "口径: Accrual", f"货币: {currency}",
        f"结余变化: {surplus:f}", f"收入变化: {revenue:f}",
        f"费用变化: {expense:f}", f"结余方向: {direction(surplus)}",
    ))
    return Value("OperationsReport", (org, now, prior, "Accrual", currency), text)


def operations_report(scope, feeds) -> str:
    period_scopes(scope)
    catalog = parse(Path(__file__).with_name("report.ancl").read_text(encoding="utf-8"))
    resolver = extend(standard_resolver(feeds), "operations_report", catalog,
                      {"report.format": _format_report})
    resolution = resolver.resolve("OperationsReport", scope=scope)
    if resolution.status != "SAT":
        raise ValueError(f"{resolution.status}: {'; '.join(resolution.planning.diagnostics)}")
    return resolution.execution.result.payload
