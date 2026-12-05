"""Measure the recorded V0.1 compiler from its Git object without a checkout."""
from collections import Counter
from decimal import Decimal
from pathlib import Path
import subprocess
import sys
from types import ModuleType

from ancl.core import Host, Implementation, solve_goal
from .planning import Case, _binding, _oracle_result, _source, nominal_cases
from .oracle import Rule, Shape

BASE = "449de36efd1a1633b13af89db3aaae5414030ee0"


def load_baseline():
    root = Path(__file__).resolve().parents[1]
    historical = subprocess.check_output(
        ["git", "show", f"{BASE}:ancl/core.py"], cwd=root, text=True, encoding="utf-8"
    )
    module = ModuleType("ancl._experiment_v01")
    sys.modules[module.__name__] = module
    exec(compile(historical, f"{BASE}:ancl/core.py", "exec"), module.__dict__)
    return module


def model(case, host_type, adapter_type, *, current=False):
    program = _source(case)
    implementations = {}
    for rule, contract in zip(case.rules, program.capabilities):
        for i in range(rule.implementations):
            name = _binding(rule, i)
            assurance = {"deterministic": True} if current else {}
            implementations[name] = adapter_type(name, contract, lambda _, __: Decimal(0), **assurance)
    return program, host_type({}, implementations)


def diamond(size):
    types = tuple(Shape(f"T{i}") for i in range(size))
    rules = (Rule("Layer0", (), types[0]), *(Rule(f"Layer{i}", (types[i - 1], types[i - 1]), types[i])
                                           for i in range(1, size)))
    return Case(f"repeated-pure-layer/{size}", (), rules, types[-1])


def renamed_candidate(dead, fast):
    layers = diamond(13)
    goal = Shape("Answer")
    have, want = Shape("Gate", ("B",)), Shape("Gate", ("A",))
    rules = (*layers.rules, Rule(dead, (layers.goal, want), goal), Rule(fast, (), goal))
    return Case("renamed-candidate", ((have, have),), rules, goal)


def old_selection(old, case):
    program, host = model(case, old.Host, old.Implementation)
    try:
        plan = old.compile_goal(program, host, case.grants)
    except old.CompileError as error:
        return {"diagnostics": str(error)}
    return {"result": plan.result, "steps": len(plan.steps)}


def experiment():
    old = load_baseline()
    counts = Counter()
    for case in nominal_cases():
        program, host = model(case, old.Host, old.Implementation)
        try:
            old.compile_goal(program, host, case.grants)
        except old.CompileError as error:
            if "limit" in str(error):
                raise AssertionError(f"{case.name}: V0.1 cutoff") from error
            found = False
        else:
            found = True
        if _oracle_result(case) != found:
            raise AssertionError(f"{case.name}: V0.1 and independent oracle disagree")
        counts["SAT" if found else "UNSAT"] += 1

    layers = []
    for size in (12, 13):
        case = diamond(size)
        program, host = model(case, old.Host, old.Implementation)
        try:
            previous = {"steps": len(old.compile_goal(program, host, frozenset()).steps)}
        except old.CompileError as error:
            previous = {"diagnostics": str(error)}
        program, host = model(case, Host, Implementation, current=True)
        current = solve_goal(program, host, frozenset())
        if current.plan is None or len(current.plan.steps) != size:
            raise AssertionError(f"{case.name}: V0.2 did not produce the expected shared plan")
        layers.append({"layers": size, "v0.1": previous,
                       "v0.2": {"steps": len(current.plan.steps), "status": current.status,
                                "visits": current.visits, "memo_hits": current.memo_hits}})

    renames = []
    for dead, fast in (("ADead", "ZFast"), ("ZDead", "AFast")):
        case = renamed_candidate(dead, fast)
        program, host = model(case, Host, Implementation, current=True)
        current = solve_goal(program, host, case.grants)
        if current.plan is None or tuple(step.contract.name for step in current.plan.steps) != (fast,):
            raise AssertionError(f"{dead}/{fast}: shallow valid alternative was missed")
        renames.append({"dead": dead, "fast": fast, "v0.1": old_selection(old, case),
                        "v0.2": {"steps": len(current.plan.steps), "visits": current.visits}})
    unknown, known = Shape("Fact", ("?",)), Shape("Fact", ("A",))
    case = Case("concrete-fact-priority", ((unknown, known), (known, known)), (), known)
    program, host = model(case, Host, Implementation, current=True)
    current = solve_goal(program, host, case.grants)
    if current.plan is None or current.plan.result != "given:g1":
        raise AssertionError("the concrete fact was shadowed")
    return {"baseline": BASE, "nominal": {"graphs": 1024, "judgments": sum(counts.values()),
                                         "matched": dict(counts)}, "layered": layers,
            "candidate_name_probe": renames, "fact_priority_probe": {
                "v0.1": old_selection(old, case), "v0.2": current.plan.result}}
