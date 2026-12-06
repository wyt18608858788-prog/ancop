"""Reusable year-over-year operating surplus comparison."""

from pathlib import Path

from ancl.semantics import Value
from ancl.syntax import parse
from experiments.semantic_finance.host import finance_resolver
from experiments.standard_tools.data import change_amount, direction, period_scopes
from experiments.standard_tools.registration import extend


def _compare(inputs, parameters):
    scope = {
        "Org": parameters["O"],
        "CurrentPeriod": parameters["Now"],
        "ComparisonPeriod": parameters["Prior"],
        "Basis": "Accrual",
        "Currency": parameters["C"],
    }
    period_scopes(scope)
    return Value("SurplusChange", tuple(scope.values()),
                 change_amount(inputs["current"].payload, inputs["comparison"].payload))


def standard_resolver(feeds):
    catalog = parse(Path(__file__).with_name("standard.ancl").read_text(encoding="utf-8"))
    return extend(finance_resolver(feeds), "standard", catalog, {"standard.compare": _compare})


def surplus_change(scope, feeds):
    period_scopes(scope)
    resolution = standard_resolver(feeds).resolve("SurplusChange", scope=scope)
    if resolution.status != "SAT":
        raise ValueError(f"{resolution.status}: {'; '.join(resolution.planning.diagnostics)}")
    amount = resolution.execution.result.payload
    return amount, direction(amount)
