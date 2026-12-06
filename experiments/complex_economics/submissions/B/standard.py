from experiments.complex_economics.data import Metric, observations
from experiments.standard_tools.data import change_amount


def subtract(first, second):
    for metric in (first, second):
        if metric.status != "OK":
            return Metric.unavailable(metric.status)
    try:
        return Metric.ready(change_amount(first.amount, second.amount), *first.sources, *second.sources)
    except Exception:
        return Metric.unavailable("EXECUTION_FAILED")


def analyze(scope, feeds, grants):
    facts = observations(scope, feeds, grants)
    revenue, expense = facts["revenue"], facts["expense"]
    surplus = subtract(revenue, expense)
    his_net = subtract(facts["charge"], facts["refund"])
    return {"revenue": revenue, "expense": expense, "surplus": surplus,
            "his_net": his_net, "gap": subtract(revenue, his_net)}
