"""Reproducible V0.2 planner comparison. Run with python -B -m experiments.planning."""
import argparse
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from itertools import combinations, product
import json
import random

from ancl.checker import check_plan
from ancl.core import Host, Implementation, Value, run, solve_goal
from ancl.syntax import parse

from .oracle import Proof, Rule, Shape, reachable, valid_proof

SEED = 20261204


@dataclass(frozen=True)
class Case:
    name: str
    givens: tuple[tuple[Shape, Shape], ...]  # declared and runtime types
    rules: tuple[Rule, ...]
    goal: Shape
    allow: tuple[str, ...] = ("pure",)
    grants: frozenset[str] = frozenset()
    result_amount: int = 7
    reads: int = 0
    counted: tuple[str, int] | None = None
    proof_height: int = 4


def _type(shape):
    return shape.name + ("<" + ",".join(shape.attrs) + ">" if shape.attrs else "")


def _require(condition, case, message):
    if not condition:
        raise AssertionError(f"{case.name}: {message}")


def _binding(rule, version):
    return f"fixture.{rule.name}_{version}"


def _source(case):
    shapes = (case.goal, *(s for s, _ in case.givens),
              *(s for rule in case.rules for s in (*rule.inputs, rule.output)))
    types = {s.name: len(s.attrs) for s in shapes}
    lines = []
    for name, arity in types.items():
        dims = tuple(f"D{i}" for i in range(arity))
        lines.append(f"type {_type(Shape(name, dims))}: decimal;")
    lines.extend(f"given g{i}: {_type(declared)};" for i, (declared, _) in enumerate(case.givens))
    for rule in case.rules:
        params = sorted({a[1:] for s in (*rule.inputs, rule.output)
                         for a in s.attrs if a.startswith("$")})
        ports = " ".join(f"p{i}: {_type(s)};" for i, s in enumerate(rule.inputs))
        permission = f"permission: {rule.permission};" if rule.permission else ""
        equalities = " ".join(f"require {a} == {b};" for a, b in rule.equalities)
        lines.append(f"capability {_type(Shape(rule.name, tuple(params)))}@1 {{ "
                     f"input {{ {ports} }} output out: {_type(rule.output)}; "
                     f"effect: {rule.effect}; {permission} {equalities} }}")
        for version in reversed(range(rule.implementations)):
            lines.append(f"implement {rule.name}@1 = {_binding(rule, version)};")
    lines.append(f"goal Wanted {{ output: {_type(case.goal)}; allow: {','.join(case.allow)}; "
                 "resolve: registry; compose: auto; }")
    return parse("\n".join(lines))


def _adapter(rule, implementation, calls):
    def callback(inputs, parameters):
        calls.append((implementation, rule.effect, rule.name))
        attrs = tuple(parameters.get(a[1:], "A") if a.startswith("$") else a for a in rule.output.attrs)
        amount = sum((v.payload for v in inputs.values()), Decimal(0)) if inputs else Decimal(1)
        return Value(rule.output.name, attrs, amount)
    return callback


def _oracle_result(case):
    return reachable(tuple(s for s, _ in case.givens), case.rules, case.goal,
                     frozenset(case.allow), case.grants, proof_height=case.proof_height)


def compare(case):
    allowed = frozenset(case.allow)
    expected = "SAT" if _oracle_result(case) else "UNSAT"
    calls = []
    program = _source(case)
    implementations = {}
    origins = {}
    for rule, cap in zip(case.rules, program.capabilities):
        for version in range(rule.implementations):
            name = _binding(rule, version)
            source = f"seed.{name}" if rule.effect == "read" else None
            if source:
                origins[source] = frozenset({source})
            implementations[name] = Implementation(
                name, cap, _adapter(rule, name, calls), source,
                deterministic=rule.effect == "pure" and rule.deterministic)
    host = Host({}, implementations, origins)
    result = solve_goal(program, host, case.grants)
    _require(result.status == expected, case, f"oracle={expected}, planner={result.status} {result.diagnostics}")
    _require(not calls, case, "planning called an adapter")
    plan = result.plan
    if plan is None:
        _require(expected == "UNSAT", case, "SAT result has no plan")
        return result.status, 0, 0
    check_plan(plan, host, case.grants)
    _require(not calls, case, "checking a plan called an adapter")
    modeled = {rule.name: rule for rule in case.rules}
    proof = {f"given:g{i}": Proof(i) for i in range(len(case.givens))}
    for step in plan.steps:
        rule = modeled.get(step.contract.name)
        _require(rule is not None, case, f"unexpected contract {step.contract.name}")
        bindings = {_binding(rule, version) for version in range(rule.implementations)}
        _require({step.implementation, *step.alternatives} == bindings,
                 case, "implementation set differs from the independent model")
        _require(step.contract.effect == rule.effect and rule.effect in allowed and
                 rule.effect in {"pure", "read"} and
                 (rule.permission is None or rule.permission in case.grants),
                 case, f"unexpected effect or permission for {rule.name}")
        proof[step.id] = Proof(rule, tuple(proof[edge.source] for edge in step.inputs))
    _require(valid_proof(proof[plan.result], case.goal, tuple(s for s, _ in case.givens)),
             case, "independent proof check rejected the selected plan")

    facts = {f"g{i}": Value(actual.name, actual.attrs, Decimal(7))
             for i, (_, actual) in enumerate(case.givens)}
    execution = run(plan, host, case.grants, facts=facts)
    expected_value = Value(case.goal.name, case.goal.attrs, Decimal(case.result_amount))
    _require(execution.result == expected_value, case, f"runtime returned {execution.result!r}")
    _require(calls == [(step.implementation, step.contract.effect, step.contract.name)
                      for step in plan.steps], case, "runtime callback sequence differs from plan")
    _require([entry["implementation"] for entry in execution.trace] == [c[0] for c in calls],
             case, "trace implementation sequence differs from runtime callbacks")
    reads = sum(effect == "read" for _, effect, _ in calls)
    _require(reads == case.reads, case, f"read callbacks={reads}, expected {case.reads}")
    if case.counted:
        name, target_count = case.counted
        count = sum(key == name for _, _, key in calls)
        _require(count == target_count, case, f"{name} callbacks={count}, expected={target_count}")
    return result.status, len(plan.steps), reads


def nominal_cases():
    types = tuple(Shape(f"T{i}") for i in range(5))
    edges = tuple(combinations(range(5), 2))
    for mask in range(1 << len(edges)):
        rules = tuple(Rule(f"Edge_{i}_{j}", (types[i],), types[j])
                      for bit, (i, j) in enumerate(edges) if mask & (1 << bit))
        for goal in types[3:]:
            yield Case(f"forward/{mask:04x}/{goal.name}", ((types[0], types[0]),), rules, goal)


def generated_cases():
    generator = random.Random(SEED)
    variants = product(("North", "South"), (False, True), ("A", "?", "B"),
                       ("pure", "volatile", "read", "write", "transaction", "external"),
                       (False, True), (False, True))
    for names, reordered, fact, mode, allow_effect, granted in variants:
        seed = Shape(f"{names}Seed", ("$S",))
        shared = Shape(f"{names}Shared", ("$S",))
        left = Shape(f"{names}Left", ("$S",))
        right = Shape(f"{names}Right", ("$S",))
        total = Shape(f"{names}Total", ("$S",))
        effect = "pure" if mode == "volatile" else mode
        permission = None if effect == "pure" else "fixture.use"
        shared_rule = f"Base{names}"
        join_inputs = (right, left) if reordered else (left, right)
        # Rename the dead/usable candidates across the two type families.
        dead, good_name = ("ADead", "ZGood") if names == "North" else ("ZDead", "AGood")
        rules = [
            Rule(dead, (Shape(f"{names}Missing", ("$S",)),), left),
            Rule(f"Conflict{names}", (), Shape(left.name, ("B",))),
            Rule(shared_rule, (seed,), shared, effect, permission,
                 (("$S", "A"),), implementations=2, deterministic=mode != "volatile"),
            Rule(good_name, (shared,), left),
            Rule(f"Right{names}", (shared,), right),
            Rule(f"Total{names}", join_inputs, total),
            Rule(f"Unavailable{names}", (), total, implementations=0),
        ]
        bad = Shape(seed.name, ("B",))
        declared = Shape(seed.name, (fact,))
        actual = Shape(seed.name, ("A" if fact == "?" else fact,))
        givens = ((bad, bad), (declared, actual))
        if reordered:
            generator.shuffle(rules)
            givens = givens[::-1]
        allow = ("pure", effect) if allow_effect and effect != "pure" else ("pure",)
        grants = frozenset({"fixture.use"}) if granted else frozenset()
        name = f"diamond/{names}/{int(reordered)}/{fact}/{mode}/{int(allow_effect)}/{int(granted)}"
        yield Case(name, givens, tuple(rules), Shape(total.name, ("A",)), allow, grants,
                   result_amount=14, reads=2 if mode == "read" else 0,
                   counted=(shared_rule, 1 if mode == "pure" else 2), proof_height=3)

    a, b = Shape("A"), Shape("B")
    cycle = (Rule("AToB", (a,), b), Rule("BToA", (b,), a))
    for givens in ((), ((a, a),)):
        yield Case(f"cycle/{bool(givens)}", givens, cycle, b)
    yield Case("constant-contradiction", (), (Rule("False", (), b, equalities=(("X", "Y"),)),), b)

    left, right = Shape("Left", ("$S",)), Shape("Right", ("$S",))
    total = Shape("Total")
    read = Rule("ReadLeft", (), left, "read", "fixture.use")
    combine = Rule("Combine", (left, right), total)
    for attr in ("A", "?"):
        declaration = Shape(right.name, (attr,))
        actual = Shape(right.name, ("A",))
        yield Case(f"read_scope/{attr}", ((declaration, actual),), (combine, read), total,
                   ("pure", "read"), frozenset({"fixture.use"}), result_amount=8, reads=1,
                   proof_height=2)

    left_a, right_a = Shape("Left", ("A",)), Shape("Right", ("A",))
    for right_attr in ("A", "B", "?"):
        decl = Shape(right.name, (right_attr,))
        actual = right_a if right_attr == "?" else decl
        yield Case(f"join/{right_attr}", ((left_a, left_a), (decl, actual)),
                   (combine,), total, result_amount=14, proof_height=1)

    wildcard, a, b = Shape("Slot", ("?",)), Shape("Slot", ("A",)), Shape("Slot", ("B",))
    rule = Rule("Consume", (a, b), total)
    yield Case("single-dynamic-identity", ((wildcard, a),), (rule,), total, proof_height=1)


def _summarize(cases):
    counts = Counter({"SAT": 0, "UNSAT": 0, "UNKNOWN": 0})
    steps = reads = 0
    for case in cases:
        status, executed, read_count = compare(case)
        counts[status] += 1
        steps += executed
        reads += read_count
    return {"judgments": sum(counts.values()), "matched": dict(counts),
            "executed_steps": steps, "read_callbacks": reads}


def experiments():
    return {"seed": SEED, "nominal": {"graphs": 1024, **_summarize(nominal_cases())},
            "generated": _summarize(generated_cases())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", action="store_true", help="measure the fixed V0.1 source in Git")
    args = parser.parse_args()
    if args.baseline:
        from .baseline import experiment
        result = experiment()
    else:
        result = experiments()
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
