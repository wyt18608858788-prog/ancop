"""Reproduce the bounded joint-binding probe on R1 and the current planner."""
import argparse
from collections import Counter
from decimal import Decimal
from itertools import product
import json
import sys
from time import perf_counter_ns
from types import SimpleNamespace

from ancl.core import Host, Implementation, SearchLimits, Value, run, solve_goal
from ancl.syntax import parse

from .r1 import baseline_solver

R2_BASE = "d0d11c4c27db8e2d01961180776bd968ea79858f"
PORT_PERMUTATIONS = (
    (11, 12), (0, 1), (0, 12), (5, 6), (12, 11),
)


def joint_fixture(positions, dead_first, declaration_reversed, registration_reversed):
    dead, fast = ("ADead", "ZFast") if dead_first else ("ZDead", "AFast")
    fillers = iter(f"p{i}: A;" for i in range(11))
    constrained = {positions[0]: "left: B<L>;", positions[1]: "right: B<R>;"}
    ports = [constrained[i] if i in constrained else next(fillers) for i in range(13)]
    declarations = [
        f"capability {dead}@1 {{ input {{ {' '.join(ports)} }} output out: Result; effect: pure; }}",
        f"capability {fast}@1 {{ input {{}} output out: Result; effect: pure; }}",
    ]
    bindings = [f"implement {dead}@1 = probe.dead;", f"implement {fast}@1 = probe.fast;"]
    if declaration_reversed:
        declarations.reverse()
        bindings.reverse()
    program = parse("\n".join((
        "type A: decimal; type B<Scope>: decimal; type Result: decimal;",
        "given a: A; given b: A; given wildcard: B<?>;",
        *declarations, *bindings,
        "goal G { output: Result; allow: pure; resolve: registry; compose: auto; }",
    )))
    contracts = {c.name: c for c in program.capabilities}
    implementations = [
        ("probe.dead", Implementation("probe.dead", contracts[dead], lambda _, __: Value("Result", (), Decimal(99)))),
        ("probe.fast", Implementation("probe.fast", contracts[fast], lambda _, __: Value("Result", (), Decimal(1)))),
    ]
    if registration_reversed:
        implementations.reverse()
    return program, Host({}, dict(implementations))


def measured_baseline():
    solve = baseline_solver(R2_BASE)
    module = sys.modules[solve.__module__]
    lower, index = module.lower, module.Search.__init__
    setup_ns = 0

    def time_setup(function):
        def wrapped(*args, **kwargs):
            nonlocal setup_ns
            start = perf_counter_ns()
            try:
                return function(*args, **kwargs)
            finally:
                setup_ns += perf_counter_ns() - start
        return wrapped

    module.lower, module.Search.__init__ = time_setup(lower), time_setup(index)

    def timed_solve(*args, **kwargs):
        nonlocal setup_ns
        setup_ns = 0
        outcome = solve(*args, **kwargs)
        return SimpleNamespace(**vars(outcome), preprocessing_ns=setup_ns)

    return timed_solve


def measure(solver=solve_goal, *, baseline=False):
    counts, total, peak = Counter(), Counter(), Counter()
    probes = {}
    for case in product(PORT_PERMUTATIONS, (True, False), (False, True), (False, True)):
        program, host = joint_fixture(*case)
        start = perf_counter_ns()
        outcome = solver(program, host, frozenset())
        elapsed = perf_counter_ns() - start
        counts[outcome.status] += 1
        work = {"visits": outcome.visits, "support_preparations": outcome.support_preparations,
                "support_probes": outcome.support_probes, "joint_probes": getattr(outcome, "joint_probes", 0),
                "joint_fallbacks": getattr(outcome, "joint_fallbacks", 0),
                "preprocessing_ns": getattr(outcome, "preprocessing_ns", 0), "solve_ns": elapsed}
        for label, amount in work.items():
            total[label] += amount
            peak[label] = max(peak[label], amount)
        if case in (((11, 12), True, False, False), ((11, 12), False, False, False),
                    ((0, 1), True, False, False)):
            probes[str(case[:2])] = {"status": outcome.status, **work}
        if outcome.status == "SAT":
            assert [step.implementation for step in outcome.plan.steps] == ["probe.fast"], case
            if not baseline:
                assert run(outcome.plan, host, frozenset()).result.payload == Decimal(1), case
    results = {"counts": dict(counts), "total": dict(total), "peak": dict(peak), "probes": probes}
    if baseline:
        program, host = joint_fixture((11, 12), True, False, False)
        outcome = solver(program, host, frozenset(), limits=SearchLimits(max_visits=20000))
        results["enlarged_budget_diagnostic"] = {"status": outcome.status, "visits": outcome.visits}
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    print(json.dumps(measure(measured_baseline() if args.baseline else solve_goal,
                             baseline=args.baseline), indent=2, sort_keys=True))
