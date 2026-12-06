"""Chinese operating report built on the reusable economics analysis."""

import standard
from experiments.complex_economics.data import previous_scope
from experiments.standard_tools.data import change_amount


def _amount(metric):
    return format(metric.amount, "f") if metric.status == "OK" else f"不可计算 ({metric.status})"


def _change(current, prior):
    for metric in (current, prior):
        if metric.status != "OK":
            return f"不可计算 ({metric.status})"
    try:
        return format(change_amount(current.amount, prior.amount), "f")
    except Exception:
        return "不可计算 (EXECUTION_FAILED)"


def _source(metric):
    return ", ".join(metric.sources) if metric.status == "OK" else f"不可计算 ({metric.status})"


def operations_report(scope, feeds, grants) -> str:
    prior_scope = previous_scope(scope)
    grants = frozenset(grants)
    current = standard.analyze(scope, feeds, grants)
    prior = standard.analyze(prior_scope, feeds, grants)
    current_revenue, prior_revenue = current["revenue"], prior["revenue"]
    if current_revenue.status == prior_revenue.status == "OK":
        source_change = "未变化" if current_revenue.sources == prior_revenue.sources else "已变化"
    else:
        source_change = "不可比较"
    lines = (
        ("科室", scope["Org"]), ("当期", scope["Period"]),
        ("同期", prior_scope["Period"]), ("口径", scope["Basis"]),
        ("币种", scope["Currency"]),
        ("当期结余", _amount(current["surplus"])), ("同期结余", _amount(prior["surplus"])),
        ("结余变化", _change(current["surplus"], prior["surplus"])),
        ("当期净收费", _amount(current["his_net"])), ("同期净收费", _amount(prior["his_net"])),
        ("净收费变化", _change(current["his_net"], prior["his_net"])),
        ("当期财务来源", _source(current_revenue)), ("同期财务来源", _source(prior_revenue)),
        ("财务来源变化", source_change),
    )
    return "\n".join(f"{label}: {value}" for label, value in lines)
