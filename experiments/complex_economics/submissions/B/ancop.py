from __future__ import annotations

from ancl.capability_definition import build_catalog, capability
from ancl.syntax import TypeDecl
from experiments.complex_economics.catalog import planning_context
from experiments.complex_economics.data import DIMENSIONS, Metric
from experiments.standard_tools.data import change_amount
from standard import subtract


@capability("CalculateHISNet", version=1, effect="pure")
def calculate_his_net(charge: "HISCharge<$O,$P,Billing,$C>",
                      refund: "HISRefund<$O,$P,Billing,$C>") -> "HISNet<$O,$P,Billing,$C>":
    return change_amount(charge.payload, refund.payload)


HIS_TOOLS = build_catalog("his_net", calculate_his_net,
                          types=(TypeDecl("HISNet", DIMENSIONS, "decimal"),))


def _resolve(resolver, target, scope, *dependencies):
    for metric in dependencies:
        if metric.status != "OK":
            return Metric.unavailable(metric.status)
    try:
        resolution = resolver.resolve(target, scope=scope)
        if resolution.status != "SAT":
            return Metric.unavailable("UNKNOWN" if resolution.status == "UNKNOWN" else "NO_PATH")
        execution = resolution.execution
        return Metric.ready(execution.result.payload, *execution.value_provenance.labels)
    except Exception:
        return Metric.unavailable("EXECUTION_FAILED")


def analyze(scope, feeds, grants):
    resolver, facts = planning_context(scope, feeds, grants)
    resolver = HIS_TOOLS.register(resolver)
    revenue, expense = facts["revenue"], facts["expense"]
    surplus = _resolve(resolver, "Surplus", scope, revenue, expense)
    billing_scope = {**scope, "Basis": "Billing"}
    his_net = _resolve(resolver, "HISNet", billing_scope, facts["charge"], facts["refund"])
    return {"revenue": revenue, "expense": expense, "surplus": surplus,
            "his_net": his_net, "gap": subtract(revenue, his_net)}
