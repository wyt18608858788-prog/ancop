"""Reusable monthly hospital economics analysis."""

from experiments.complex_economics.data import Metric, observations
from experiments.standard_tools.data import change_amount


def _difference(left, right):
    for metric in (left, right):
        if metric.status != "OK":
            return Metric.unavailable(metric.status)
    try:
        amount = change_amount(left.amount, right.amount)
    except Exception:
        return Metric.unavailable("EXECUTION_FAILED")
    return Metric.ready(amount, *left.sources, *right.sources)


def analyze(scope, feeds, grants) -> dict:
    facts = observations(scope, feeds, grants)
    revenue = facts["revenue"]
    expense = facts["expense"]
    surplus = _difference(revenue, expense)
    his_net = _difference(facts["charge"], facts["refund"])
    gap = _difference(revenue, his_net)
    return {
        "revenue": revenue,
        "expense": expense,
        "surplus": surplus,
        "his_net": his_net,
        "gap": gap,
    }
