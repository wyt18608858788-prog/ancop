"""Same-height R1 probe for the 13-port dead candidate and direct producer."""
import argparse
from collections import Counter
from decimal import Decimal
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
from types import ModuleType

from ancl.core import Host, Implementation, SearchLimits, Value, run, solve_goal
from ancl.syntax import parse


R1_BASE = "f7d0f1ec07515f73b599a5391be7968c56ce2cfc"


def candidate_fixture(position, dead_first, declaration_reversed, registration_reversed):
    dead, fast = ("ADead", "ZFast") if dead_first else ("ZDead", "AFast")
    ports = [f"p{i}: A;" for i in range(12)]
    ports.insert(position, "gate: B<Right>;")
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
        "given a: A; given b: A; given wrong: B<Wrong>;",
        *declarations, *bindings,
        "goal G { output: Result; allow: pure; resolve: registry; compose: auto; }",
    )))
    contracts = {contract.name: contract for contract in program.capabilities}
    implementations = [
        ("probe.dead", Implementation("probe.dead", contracts[dead],
                                      lambda _, __: Value("Result", (), Decimal(99)))),
        ("probe.fast", Implementation("probe.fast", contracts[fast],
                                      lambda _, __: Value("Result", (), Decimal(1)))),
    ]
    if registration_reversed:
        implementations.reverse()
    return program, Host({}, dict(implementations))


def search_matrix(solver=solve_goal, *, limits=SearchLimits(), execute=True):
    counts = Counter()
    max_visits = max_probes = max_support_requests = max_preparations = total_visits = 0
    for position, first, declarations, registration in product(range(13), (False, True), (False, True), (False, True)):
        case = position, first, declarations, registration
        program, host = candidate_fixture(*case)
        result = solver(program, host, frozenset(), limits=limits)
        counts[result.status] += 1
        max_visits = max(max_visits, result.visits)
        total_visits += result.visits
        max_preparations = max(max_preparations, getattr(result, "support_preparations", 0))
        max_probes = max(max_probes, getattr(result, "support_probes", 0))
        max_support_requests = max(max_support_requests, getattr(result, "support_requests", 0))
        if result.status == "SAT":
            assert len(result.plan.steps) == 1 and result.plan.steps[0].implementation == "probe.fast", case
            if execute:
                assert run(result.plan, host, frozenset()).result.payload == Decimal(1), case
    return {"counts": dict(counts), "max_visits": max_visits, "total_visits": total_visits,
            "max_support_preparations": max_preparations, "max_support_probes": max_probes,
            "max_support_requests": max_support_requests}


def search_probes(solver=solve_goal, *, baseline=False):
    outcomes = {}
    for label, case in (("dead_first_tail", (12, True, False, False)),
                        ("fast_first_tail", (12, False, False, False)),
                        ("dead_first_head", (0, True, False, False))):
        program, host = candidate_fixture(*case)
        result = solver(program, host, frozenset())
        outcomes[label] = {"status": result.status, "visits": result.visits,
                           "support_probes": getattr(result, "support_probes", 0),
                           "support_requests": getattr(result, "support_requests", 0)}
    result = {"default": search_matrix(solver, execute=not baseline), "probes": outcomes}
    if baseline:
        program, host = candidate_fixture(12, True, False, False)
        diagnostic = solver(program, host, frozenset(), limits=SearchLimits(max_visits=20000))
        result["baseline_tail_budget_probe"] = {"status": diagnostic.status, "visits": diagnostic.visits}
    return result


def baseline_solver(base=R1_BASE):
    # Read the fixed compiler source in memory. Both versions use the same
    # unchanged ANCL syntax, registry lowering and Plan Checker.
    root = Path(__file__).resolve().parents[1]
    source = subprocess.check_output(
        ["git", "show", f"{base}:ancl/core.py"], cwd=root, text=True, encoding="utf-8"
    )
    module = ModuleType("ancl._experiment_r1_base")
    sys.modules[module.__name__] = module
    exec(compile(source, f"{base}:ancl/core.py", "exec"), module.__dict__)
    return module.solve_goal


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    solver = baseline_solver() if args.baseline else solve_goal
    print(json.dumps(search_probes(solver, baseline=args.baseline), indent=2, sort_keys=True))
